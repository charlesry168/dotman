# dotman

Minimal dotfile manager — moves files to a git repo and replaces them with symlinks.

## Usage

```bash
# Initialize (point to your dotfiles repo)
dotman init ~/dotfiles

# Add a dotfile (moves it to repo, creates symlink)
dotman add ~/.bashrc
dotman add ~/.vimrc --name vimrc

# Link all tracked files on a new machine
dotman link
dotman link --backup     # backup existing files first
dotman link --force      # overwrite without asking

# Remove a symlink (leave file in repo)
dotman unlink ~/.bashrc
dotman unlink ~/.bashrc --restore   # copy back from repo

# Check status
dotman status
dotman list
```

## Workflow

```
# On your main machine
dotman init ~/dotfiles
dotman add ~/.bashrc
dotman add ~/.gitconfig
dotman add ~/.config/starship.toml --name starship.toml
cd ~/dotfiles && git add . && git commit -m "add dotfiles" && git push

# On a new machine
git clone git@github.com:you/dotfiles ~/dotfiles
dotman init ~/dotfiles
dotman link --backup
```

## Config

Stored in `~/.dotman.json` — tracks repo path and all managed symlinks.
