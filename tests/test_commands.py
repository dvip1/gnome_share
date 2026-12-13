# SPDX-License-Identifier: GPL-3.0-or-later
from dataclasses import replace
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gnome_share.commands import CommandDrafts, CommandError, new_command


class CommandDraftsTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.profile = Path(scratch.name)
        self.root = self.profile / "gnome-share" / "command-drafts"
        self.store = CommandDrafts(self.root)

    def test_load_missing_drafts_does_not_create_settings(self):
        self.assertEqual(self.store.load("phone"), ())
        self.assertFalse(self.root.exists())

    def test_save_edit_remove_and_keep_device_drafts_separate(self):
        draft = new_command("  Gerät 📱  ", "printf '%s\\n' '東京, Æ'\n")
        self.assertEqual(draft.name, "Gerät 📱")
        self.assertEqual(self.store.save("first_phone", [draft], expected=()), (draft,))
        self.assertEqual(CommandDrafts(self.root).load("first_phone"), (draft,))
        self.assertEqual(self.store.load("second_phone"), ())
        edited = replace(draft, name="Revised", command="  echo revised  ")
        self.assertEqual(self.store.save("first_phone", [edited], expected=(draft,)), (edited,))
        self.assertEqual(self.store.load("first_phone")[0].id, draft.id)
        self.assertEqual(self.store.save("first_phone", [], expected=(edited,)), ())
        self.assertEqual(self.store.load("first_phone"), ())

    def test_stale_edit_does_not_replace_saved_drafts(self):
        draft = new_command("A", "alpha")
        self.store.save("phone", [draft], expected=())
        with self.assertRaisesRegex(CommandError, "another window"):
            CommandDrafts(self.root).save("phone", [new_command("B", "beta")], expected=())
        self.assertEqual(self.store.load("phone"), (draft,))

    def test_duplicate_name_and_id_are_rejected(self):
        draft = new_command("First", "alpha")
        with self.assertRaisesRegex(CommandError, "different name"):
            self.store.save("phone", [draft, new_command("first", "beta")])
        with self.assertRaisesRegex(CommandError, "Duplicate"):
            self.store.save("phone", [draft, replace(draft, name="Second")])
        self.assertFalse(self.root.exists())

    def test_blank_and_invalid_text_is_rejected(self):
        for name, command in [("", "text"), ("two\nlines", "text"), ("Name", "  "), ("Name", "a\0b")]:
            with self.subTest(name=name, command=command):
                with self.assertRaises(CommandError):
                    new_command(name, command)

    def test_opaque_device_id_stays_in_private_draft_directory(self):
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.profile)}):
            draft = new_command("Sample", "opaque text")
            CommandDrafts().save("../../outside", [draft])
        output, = list(self.root.iterdir())
        self.assertEqual(stat.S_IMODE(self.root.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
        self.assertEqual(self.store.load("../../outside"), (draft,))
        self.assertEqual(self.store.load("outside"), ())

    def test_legacy_kde_configuration_is_not_read_or_written(self):
        kde = self.profile / "kdeconnect" / "phone" / "kdeconnect_runcommand"
        kde.mkdir(parents=True)
        existing = kde / "config"
        original = b"[General]\ncommands=legacy\n"
        existing.write_bytes(original)
        self.assertEqual(self.store.load("phone"), ())
        self.store.save("phone", [new_command("Draft", "demo")])
        self.assertEqual(existing.read_bytes(), original)

    def test_invalid_existing_data_is_kept_for_recovery(self):
        self.store.save("phone", [])
        output, = list(self.root.iterdir())
        invalid = '{"version": 2, "commands": []}'
        output.write_text(invalid)
        with self.assertRaises(CommandError):
            self.store.load("phone")
        with self.assertRaises(CommandError):
            self.store.save("phone", [new_command("A", "alpha")])
        self.assertEqual(output.read_text(), invalid)

    def test_failed_replacement_preserves_previous_data_and_cleans_up(self):
        draft = new_command("A", "alpha")
        self.store.save("phone", [draft])
        with patch("gnome_share.commands.os.replace", side_effect=OSError("failed")):
            with self.assertRaisesRegex(CommandError, "Could not save"):
                self.store.save("phone", [new_command("B", "beta")], expected=(draft,))
        self.assertEqual(self.store.load("phone"), (draft,))
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_symlinked_store_is_not_used(self):
        self.root.parent.mkdir()
        other = self.profile / "other"
        other.mkdir(mode=0o700)
        self.root.symlink_to(other, target_is_directory=True)
        with self.assertRaises(CommandError):
            self.store.save("phone", [new_command("A", "alpha")])
        self.assertEqual(list(other.iterdir()), [])
