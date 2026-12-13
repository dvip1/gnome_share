#!/usr/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Verify stock KDE Connect settings encoding in a disposable profile.
set -euo pipefail
cd "$(dirname "$0")/.."

scratch=$(mktemp -d /tmp/gnome-share-command-config.XXXXXXXX)
trap 'rm -rf -- "$scratch"' EXIT
export XDG_CONFIG_HOME="$scratch/config"
device="$XDG_CONFIG_HOME/kdeconnect/fixture_phone"
settings="$device/kdeconnect_runcommand/config"
mkdir -p "$(dirname "$settings")"

# KDE's CommandsModel saves a compact UTF-8 JSON object as a QByteArray.
PYTHONPATH=src python3 - <<'PY' > "$scratch/commands.json"
import json
from gnome_share.commands import CommandDrafts, new_command

draft = new_command('Test "Gerät", 東京 📱', "printf '%s\\n' 'A, B; Æ'\n")
drafts = CommandDrafts()
drafts.save("fixture_phone", [draft], expected=())
print(json.dumps({
    entry.id: {"name": entry.name, "command": entry.command}
    for entry in drafts.load("fixture_phone")
}, ensure_ascii=False, separators=(",", ":")), end="")
PY

cat <<'CPP' > "$scratch/qsettings.cpp"
#include <QCoreApplication>
#include <QFile>
#include <QJsonDocument>
#include <QSettings>

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    const auto args = app.arguments();
    if (args.size() != 4)
        return 1;

    QFile input(args[3]);
    if (!input.open(QIODevice::ReadOnly))
        return 2;
    const auto expected = input.readAll();
    QSettings settings(args[2], QSettings::IniFormat);

    if (args[1] == QStringLiteral("write")) {
        // CommandsModel::saveCommands stores a QByteArray in this key.
        settings.setValue(QStringLiteral("commands"), expected);
        settings.sync();
        return settings.status() == QSettings::NoError ? 0 : 3;
    }

    // The receiver reads the same value as bytes for execution and as text
    // for advertisement. Verify both paths in a fresh process.
    const auto commands = settings.value(QStringLiteral("commands"));
    const auto bytes = commands.toByteArray();
    const auto text = commands.toString();
    if (!QJsonDocument::fromJson(bytes).isObject())
        return 4;
    return bytes == expected && text.toUtf8() == expected ? 0 : 5;
}
CPP

qt_flags=$(pkg-config --cflags --libs Qt6Core)
read -r -a qt_args <<< "$qt_flags"
c++ -std=c++17 "$scratch/qsettings.cpp" -o "$scratch/qsettings" "${qt_args[@]}"
"$scratch/qsettings" write "$settings" "$scratch/commands.json"
grep -Eq '^commands="?@ByteArray\(' "$settings"
"$scratch/qsettings" read "$settings" "$scratch/commands.json"

# KDE handles the separate per-device enable flag with KConfig.
for enabled in false true false; do
    kwriteconfig6 --file "$device/config" --group Plugins \
        --key kdeconnect_runcommandEnabled --type bool "$enabled"
    actual=$(kreadconfig6 --file "$device/config" --group Plugins \
        --key kdeconnect_runcommandEnabled)
    [[ $actual == "$enabled" ]]
    "$scratch/qsettings" read "$settings" "$scratch/commands.json"
done

echo 'Verified command list and plugin flag in a disposable Qt profile.'
