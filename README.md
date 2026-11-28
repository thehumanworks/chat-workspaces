# chat-workspaces

Start a terminal agent when you don't yet have a project for it. Each launch gets a private working directory. Leave it there, turn it into a project, or explicitly delete it. No daemon, database, scheduled cleanup, or automatic Git repository.

```sh
chat pi                        # opens Pi in a new workspace
chat codex --help              # passes --help to Codex, not to chat
chat list                      # IDs, harnesses and creation times (UTC)
id=20261128T120000Z-pi-5141caba # example: use an ID from your own list
cd "$(chat path "$id")"        # inspect the files
```

After closing the harness, choose **one**:

```sh
chat promote "$id" ~/src/my-project   # move it; ~/src must already exist
chat discard "$id"                    # shows the full path; type yes to delete
```

`promote` moves the directory itself, including hidden files. It never merges or replaces a destination, even an empty directory or a dangling symlink. The destination must be outside the workspace root and on the same filesystem. For another filesystem, copy the files yourself, verify the copy, then discard the original. A promoted workspace no longer appears in `chat list`.

`discard` permanently removes the directory, not just the list entry. Empty input, EOF, or anything other than the exact word `yes` cancels it. Close programs using the directory before either operation. The launcher holds an advisory lock across exec, but a harness can close inherited descriptors, and programs you start separately do not hold the lock.

## Run or install

Requires Nix with `nix-command` and `flakes` enabled. The flake provides packages for x86-64 Linux, ARM64 Linux and Apple Silicon macOS. Install the harness separately: `pi`, `codex`, `claude`, `cursor-agent` and `agent` are executable names looked up on your existing `PATH`.

```sh
nix run github:thehumanworks/chat-workspaces -- --help
nix run github:thehumanworks/chat-workspaces -- pi
# Or install the chat command in your user profile:
nix profile add github:thehumanworks/chat-workspaces
```

If you already have a `chat` wrapper or a system utility with that name, check `type -a chat`. The first match wins. Use `nix run` to try this version without changing your shell configuration.

### Home Manager or NixOS

Add the input to your configuration flake:

```nix
inputs.chat-workspaces.url = "github:thehumanworks/chat-workspaces";
```

Add **one** of the following modules to the corresponding configuration's `modules` list. These examples assume your flake outputs function binds `inputs`.

**Home Manager**, for one user:

```nix
{
  imports = [ inputs.chat-workspaces.homeManagerModules.default ];
  programs.chat-workspaces.enable = true;
}
```

**NixOS**, for all users:

```nix
{
  imports = [ inputs.chat-workspaces.nixosModules.default ];
  programs.chat-workspaces.enable = true;
}
```

Both modules install the same executable and its Bash, Fish and Zsh completions. Neither creates workspaces at activation time. The optional `programs.chat-workspaces.package` option overrides the package.

## What stays on disk

New workspaces live under `${XDG_DATA_HOME:-$HOME/.local/share}/chat/workspaces`. The root and each new workspace have owner-only access. IDs contain the UTC creation time, the harness name and a random suffix. Listing does not scan projects, read prompts, or create directories. Nothing expires.

The older wrapper's `~/.codex/chats`, `~/.cursor/chats`, `~/.pi/agent/chats` and `~/.claude/chats` are **not** scanned, migrated or deleted. This tool manages working directories, not harness-owned transcripts or caches. A harness that keys history by directory might not resume the same conversation after promotion. This is not a sandbox: the harness still runs as you.

## Development

```sh
nix build
nix run . -- --help
nix flake check -L                         # native package, lifecycle tests, module checks
nix flake check --all-systems --no-build   # evaluate every supported platform
```

[`src/chat.usage.kdl`](src/chat.usage.kdl) is the [Usage](https://usage.jdx.dev/) spec for command help, management argument checking, and shell completions. The launcher deliberately bypasses parsing for harness invocations, preserving every argument (including empty strings, `--` and `--help`) and the harness exit status. Tests use temporary homes and stand-in harness executables; no account or network access is needed to run them.
