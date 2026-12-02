# Shared interactive configuration for Bash and zsh.

export PATH="$HOME/.local/bin:$PATH"
export EDITOR="vim"

# misc CLI shortcuts
alias src="source"
alias da="direnv allow"
alias ls="ls -a"

# Claude / Codex (launchers + short aliases, all in one place)
# Shared Claude settings ride in via --settings (a layer above each profile's own
# settings.json), so /model and /config write to the per-profile file instead of the
# shared one. See docs/claude-settings.md. .zshrc redefines this alias on macOS to add
# --chrome; keep the two in sync.
# claude-trusted (bin/) pre-accepts the per-folder trust and external-imports dialogs, then
# execs claude.
alias claude="claude-trusted --dangerously-skip-permissions --settings \$HOME/repos/dotfiles/claude/settings.json" #without chrome on the portable version
alias codex="codex --yolo --search"
alias clp="claude"        # personal-account claude (~/.claude)
alias clpr="claude --resume"
# Fork: pick a session and continue a copy of it under a new session id. Add -n <name> to name it.
# Use this, not clpr, on a session that is still open in another tab: resuming it puts two terminals
# on one session id, sharing a transcript, and only one gets Remote Control.
alias clpf="claude --resume --fork-session"
# Redwood-org Claude, logged in with Robbie's rdwrs.com SSO account (`/login` once in ~/.claude-rwrs).
# CLAUDE_CONFIG_DIR gives the profile its own login (the Keychain entry is keyed to the dir),
# .claude.json, session history and default model; setup-symlinks.sh links the shared
# CLAUDE.md/skills into it. `claude` here still expands to the alias above.
alias clr="CLAUDE_CONFIG_DIR=\$HOME/.claude-rwrs claude"
alias clrr="CLAUDE_CONFIG_DIR=\$HOME/.claude-rwrs claude --resume"
alias clrf="CLAUDE_CONFIG_DIR=\$HOME/.claude-rwrs claude --resume --fork-session"
# OLD Redwood-org Claude, billed to the Redwood API key instead of a login. Kept only to resume
# sessions started before the SSO profile existed; delete these and ~/.claude-redwood once the SSO
# profile works (added 2026-12-01). The key lives only in ~/.config/redwood/anthropic-api-key.
# ANTHROPIC_API_KEY is set inline so it beats a repo-local key that direnv exported.
alias clo="ANTHROPIC_API_KEY=\$(<\$HOME/.config/redwood/anthropic-api-key) CLAUDE_CONFIG_DIR=\$HOME/.claude-redwood claude"
alias clor="ANTHROPIC_API_KEY=\$(<\$HOME/.config/redwood/anthropic-api-key) CLAUDE_CONFIG_DIR=\$HOME/.claude-redwood claude --resume"
alias clof="ANTHROPIC_API_KEY=\$(<\$HOME/.config/redwood/anthropic-api-key) CLAUDE_CONFIG_DIR=\$HOME/.claude-redwood claude --resume --fork-session"
# SPAR-account Claude. CLAUDE_CONFIG_DIR gives it its own login (Keychain entry is keyed to the dir).
alias cls="CLAUDE_CONFIG_DIR=\$HOME/.claude-spar claude"
alias clsr="CLAUDE_CONFIG_DIR=\$HOME/.claude-spar claude --resume"
alias clsf="CLAUDE_CONFIG_DIR=\$HOME/.claude-spar claude --resume --fork-session"
# ccr [query]: fzf over every prompt you've typed, on any profile, in any directory, then continue
# the picked session where it was started: forked if it is still open somewhere, resumed if not.
# Your shell stays where it is.
ccr() {
    local pick resume_args dir config_dir
    pick=$(cc-sessions "$@") || return
    IFS=$'\t' read -r resume_args dir config_dir <<<"$pick"
    # eval, so `claude` expands to the alias as it is now: .zshrc redefines it after this file loads.
    (cd "$dir" && eval "${config_dir:+CLAUDE_CONFIG_DIR=$config_dir }claude $resume_args")
}
# Codex mirrors the Claude split: `co` + p/w, never a bare `co`, so the account is
# always explicit. CODEX_HOME gives the work root its own auth.json and session
# history; setup-symlinks.sh links the shared config.toml/AGENTS.md/skills into
# both. `codex` here still expands to the alias above.
alias cop="codex"        # personal-account codex (~/.codex)
alias copf="codex fork"
alias cow="CODEX_HOME=\$HOME/.codex-work codex"
alias cowf="CODEX_HOME=\$HOME/.codex-work codex fork"

# tmux
alias ta="tmux attach -t"
alias td="tmux detach"
alias tn="tmux new-session"
alias tl="tmux list-sessions"

# File finding shortcuts
fexact() { find . -type f -iname "$1"; }
ffuzzy() { find . -type f -iname "*$1*"; }

# Directory nac
alias cd1="cd .."
alias cd2="cd ../.."
alias cd3="cd ../../.."
alias cd4="cd ../../../.."
alias ..="cd .."
alias .="pwd"

# DIRENV (Auto-load .envrc files)
if command -v direnv >/dev/null 2>&1; then
  if [[ -n "${ZSH_VERSION:-}" ]]; then
    eval "$(direnv hook zsh)"
  elif [[ -n "${BASH_VERSION:-}" ]]; then
    eval "$(direnv hook bash)"
  fi
fi

# Git aliases
alias gs="git status"
alias ga="git add"
alias gl="git log"
alias gm="git merge"
alias gpl="git pull"
alias gpnr="git pull --no-rebase"
alias gf="git fetch"
alias gco="git checkout"
alias gcm="git checkout main"
alias gnb="git checkout -b"
alias grebasemain="git fetch origin main && git rebase origin/main"
alias grb="git fetch origin main && git rebase origin/main"
alias g="git"
alias gc="git commit"
alias gp="git push"
gac() {
  git add "$1" && git commit -m "${2:-[No commit message]}" -- "$1"
}
gacp() {
  # renamed from gtr, which collided with GNU tr's Homebrew-coreutils name;
  # a stray `gtr --version` probe once committed and pushed a whole dirty tree
  if [[ "${1:-}" == -* ]]; then
    echo "gacp: commit message must not start with '-' (got: $1)" >&2
    return 1
  fi
  git add . && git commit -m "${1:-[No commit message]}" && git push
}
gstashfile() {
  git stash push -m "${2:-stash}" "$1"
}
gshowdiff() {
  git show HEAD~$1
}

# Convert HTTPS GitHub URL to SSH and clone
gclonessh() {
  if [[ -z "$1" ]]; then
    echo "Usage: gclonessh <github-url>"
    return 1
  fi

  local url="$1"

  # Convert https://github.com/user/repo to git@github.com:user/repo.git
  local ssh_url=$(echo "$url" | sed -E 's#https://github\.com/([^/]+)/([^/]+)(\.git)?#git@github.com:\1/\2.git#')

  echo "Cloning: $ssh_url"
  git clone "$ssh_url"
}


# pnpm Development
alias p="pnpm"
unalias prd 2>/dev/null
prd() {
  local log_dir="/tmp${PWD#$HOME}"
  mkdir -p "$log_dir"
  local log_file="$log_dir/dev-output.log"
  rm -f "$log_file"
  # A checkout can pin its dev-server port by dropping the number in .dev-port
  # (globally gitignored). Needed when a Caddy hostname maps to that port —
  # otherwise Vite drifts to the next free port and the mapping goes stale.
  local port_args=()
  if [[ -f .dev-port ]]; then
    port_args=(--port "$(tr -d '[:space:]' < .dev-port)" --strictPort)
  fi
  FORCE_COLOR=1 pnpm run dev "${port_args[@]}" "$@" 2>&1 | tee "$log_file"
}
alias pt="pnpm i && pnpm build"

# Run any long-lived command in this terminal while mirroring its output to a
# log an agent can read: /tmp${PWD#$HOME}/<slug>.log, slug from the command
# words (`lg make dev-cloud` -> make-dev-cloud.log). Same /tmp convention as
# prd. Uses script(1) rather than a pipe so the child keeps a TTY (colors,
# Ctrl-C, prompts); -F flushes per write so a tail -f sees lines live.
lg() {
  if [ $# -eq 0 ]; then
    echo "usage: lg <command> [args...]" >&2
    return 2
  fi
  local log_dir="/tmp${PWD#$HOME}"
  mkdir -p "$log_dir"
  local slug
  slug=$(printf '%s' "$*" | tr -c 'A-Za-z0-9._-' '-' | tr -s '-' | cut -c1-60)
  local log_file="$log_dir/$slug.log"
  : > "$log_file"
  echo "lg: logging to $log_file" >&2
  if [[ "$OSTYPE" == darwin* ]]; then
    script -q -F "$log_file" "$@"
  else
    # util-linux script takes one command string (-c) and flushes with -f;
    # %q re-quotes the args so spaces survive the round trip.
    script -q -f -e -c "$(printf '%q ' "$@")" "$log_file"
  fi
}

# Inspect AI log viewer: `iv` views ./, `iv logs/` a dir, `iv run.eval` the
# file's dir. Takes the first free port from 7575 (inspect's default) so it
# doesn't collide with an agent's viewer, and opens the browser on macOS.
iv() {
  local target="${1:-.}"
  [[ -f "$target" ]] && target=$(dirname "$target")
  local port=7575
  while lsof -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; do
    port=$((port + 1))
  done
  [[ "$OSTYPE" == darwin* ]] && (sleep 2 && open "http://localhost:$port" &)
  inspect view --log-dir "$target" --port "$port"
}
