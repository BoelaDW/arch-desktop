# arch-desktop

My Hyprland desktop on Arch Linux, with a one-command installer for a fresh install.

Everything follows one theme: pick a preset (Omarchy palettes, famous
paintings, a green-phosphor hacker CRT, Windows XP and 98) or let matugen
pull colours from your wallpaper, and Hyprland, waybar, kitty, rofi, dunst,
hyprlock, GTK and the terminal tools all recolour together.

## Install

No git? Download the [zip](https://github.com/BoelaDW/arch-desktop/archive/refs/heads/main.zip), unzip it and run `bash install.sh` from inside the folder.

On a fresh Arch install (archinstall's minimal profile is fine), logged in as
your normal user:

```bash
sudo pacman -S --needed git
git clone https://github.com/BoelaDW/arch-desktop
cd arch-desktop
./install.sh
```

It asks a few questions first (apps? graphics drivers? login screen?), shows
the plan, then runs without stopping. Reboot when it's done and log in to
Hyprland.

| option | what it does |
| --- | --- |
| `-y` | take the default answer to every question |
| `--all` | yes to everything, including the ~1 GB FreeCAD download |
| `--dotfiles` | only copy the configs and scripts, no packages |
| `--dry-run` | show what it would do and change nothing |
| `--plain` | no animations |

It's safe to run again. Packages use `--needed`, and any of your own files
it would overwrite are backed up to `~/.config/.backups/arch-desktop-<date>/`.
The full log is in `~/.cache/arch-desktop-install.log`.

## What you get

| keys | |
| --- | --- |
| `SUPER+SPACE` | **liftoff**: app launcher (search, `=` maths, `>` commands, `?` web) |
| `SUPER+T` | **toolbox**: every command installed, with its help |
| `SUPER+SHIFT+T` | **palette**: theme picker with live preview |
| `SUPER+SHIFT+Z` | ASCII screensaver (also starts after 3 idle minutes) |
| `SUPER+SHIFT+V` | **pasteboard**: clipboard history |
| `SUPER+M` | **lightsout**: power menu |
| `SUPER+K` | **keymap**: every keybind, read live from `hyprland.lua` |
| `SUPER+N` | **airwave**: wi-fi |
| `SUPER+SHIFT+B` | **bluewave**: bluetooth |
| `SUPER+I` | **inkwell**: distraction-free writing |
| `SUPER+SHIFT+N` | **jot**: quick notes |
| `SUPER+SHIFT+W` | **skywatch**: live ASCII sky + weather (also a waybar chip) |
| `SUPER+SHIFT+P` | **press**: print documents |
| `Print` | screenshot a region |

Also: `sweep` (disk-cleanup TUI), `theme` (preset switcher CLI), `beltline`
(timing-belt calculator), `glance` (image viewer), `stylebook`/`stylelab`
(look pickers for the TUIs), a waybar with sparkline CPU/memory/temperature,
and a `dots` alias for the bare git repo at `~/.dotfiles` that tracks the
configs.

skywatch shows Christchurch until you tell it where you are:
`echo "<lat> <lon> <name>" > ~/.config/skywatch/location`.

## Layout

```
install.sh         the installer
sync.sh            copy this PC's live setup back into home/
packages/          package lists (desktop, apps, AUR, uv tools)
home/              files that go into your home folder, as-is
```

Paths under the home folder are stored as `__HOME__` and filled in by the
installer, so it works for any username.

## Updating the repo from my PC

```bash
./sync.sh && git add -A && git commit -m "..." && git push
```

`sync.sh` refuses to finish if any pattern in
`~/.config/arch-desktop/private-words` (kept on the PC, never in the repo)
shows up in `home/`: emails, local IPs, printer names and so on.

Credits for the palettes and wallpapers are in [CREDITS.md](CREDITS.md).
