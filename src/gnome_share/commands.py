# SPDX-License-Identifier: GPL-3.0-or-later
"""Local per-device command drafts. KDE Connect never reads this store."""

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from functools import partial
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
from tempfile import NamedTemporaryFile
from uuid import uuid4


class CommandError(ValueError):
    """A draft could not be validated, read or saved."""


@dataclass(frozen=True)
class Command:
    id: str
    name: str
    command: str


def _validate(commands: Iterable[Command]) -> tuple[Command, ...]:
    validated = []
    ids = set()
    names = set()
    for entry in commands:
        if not isinstance(entry, Command):
            raise CommandError("Invalid command draft.")
        if not isinstance(entry.id, str) or not entry.id.isascii() or not entry.id.isalnum():
            raise CommandError("Invalid command draft ID.")
        if not isinstance(entry.name, str) or not entry.name.strip():
            raise CommandError("Enter a command name.")
        if any(ord(char) < 32 or ord(char) == 127 for char in entry.name):
            raise CommandError("Use a single line for the command name.")
        if not isinstance(entry.command, str) or not entry.command.strip():
            raise CommandError("Enter a shell command.")
        if "\0" in entry.command:
            raise CommandError("The shell command contains an invalid character.")
        name = entry.name.strip()
        if name.casefold() in names:
            raise CommandError("Choose a different name for each command.")
        if entry.id in ids:
            raise CommandError("Duplicate command draft ID.")
        validated.append(Command(entry.id, name, entry.command))
        ids.add(entry.id)
        names.add(name.casefold())
    return tuple(validated)


def new_command(name: str, command: str) -> Command:
    return _validate((Command(uuid4().hex, name, command),))[0]


class CommandDrafts:
    """Keep drafts private and atomically save edits for each selected device."""

    _MAX_BYTES = 1024 * 1024

    def __init__(self, root: Path | None = None):
        if root is None:
            config_home = Path(os.environ.get("XDG_CONFIG_HOME", ""))
            if not config_home.is_absolute():
                config_home = Path.home() / ".config"
            root = config_home / "gnome-share" / "command-drafts"
        self.root = Path(root)

    @staticmethod
    def _filename(device_id: str) -> str:
        if not isinstance(device_id, str) or not device_id.strip():
            raise CommandError("A device is required to manage drafts.")
        try:
            return hashlib.sha256(device_id.encode()).hexdigest() + ".json"
        except UnicodeError as exc:
            raise CommandError("Invalid device ID.") from exc

    def _open_root(self) -> int:
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            self._check_private(fd)
            return fd
        except BaseException:
            os.close(fd)
            raise

    @staticmethod
    def _check_private(fd: int):
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise CommandError("Command draft storage needs private permissions.")

    def _read(self, root_fd: int, filename: str) -> tuple[Command, ...]:
        try:
            fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=root_fd)
        except FileNotFoundError:
            return ()
        with os.fdopen(fd, "rb") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise CommandError("Command draft storage has an invalid file.")
            self._check_private(source.fileno())
            contents = source.read(self._MAX_BYTES + 1)
        if len(contents) > self._MAX_BYTES:
            raise CommandError("The saved command draft list is too large.")
        try:
            data = json.loads(contents)
            if (
                not isinstance(data, dict)
                or type(data.get("version")) is not int
                or data["version"] != 1
                or not isinstance(data.get("commands"), list)
            ):
                raise ValueError("Unknown format")
            return _validate(Command(**entry) for entry in data["commands"])
        except (ValueError, TypeError, RecursionError) as exc:
            raise CommandError("Could not read the saved command drafts.") from exc

    def load(self, device_id: str) -> tuple[Command, ...]:
        filename = self._filename(device_id)
        try:
            root_fd = self._open_root()
        except FileNotFoundError:
            return ()
        except OSError as exc:
            raise CommandError("Could not open command draft storage.") from exc
        try:
            return self._read(root_fd, filename)
        except OSError as exc:
            raise CommandError("Could not read the saved command drafts.") from exc
        finally:
            os.close(root_fd)

    def save(
        self,
        device_id: str,
        commands: Iterable[Command],
        *,
        expected: tuple[Command, ...] | None = None,
    ) -> tuple[Command, ...]:
        filename = self._filename(device_id)
        updated = _validate(commands)
        contents = json.dumps(
            {"version": 1, "commands": [asdict(entry) for entry in updated]},
            ensure_ascii=False,
        )
        try:
            encoded = (contents + "\n").encode("utf-8")
        except UnicodeError as exc:
            raise CommandError("A command draft contains an invalid character.") from exc
        if len(encoded) > self._MAX_BYTES:
            raise CommandError("The command draft list is too large.")

        try:
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            root_fd = self._open_root()
            try:
                fcntl.flock(root_fd, fcntl.LOCK_EX)
                current = self._read(root_fd, filename)
                if expected is not None and current != expected:
                    raise CommandError("Drafts changed in another window. Reload and try again.")
                self._replace(root_fd, filename, encoded)
            finally:
                os.close(root_fd)
        except OSError as exc:
            raise CommandError("Could not save the command drafts.") from exc
        return updated

    def _replace(self, root_fd: int, filename: str, contents: bytes):
        with NamedTemporaryFile(mode="wb", prefix="draft-", dir=self.root, delete=False) as temp:
            name = Path(temp.name).name
            unlink = partial(os.unlink, name, dir_fd=root_fd)
            try:
                temp.write(contents)
                temp.flush()
                os.fsync(temp.fileno())
                os.replace(name, filename, src_dir_fd=root_fd, dst_dir_fd=root_fd)
            except BaseException:
                unlink()
                raise
