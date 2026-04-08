#!/usr/bin/env bash
#
# setup.sh — One-command setup for the User Testing Agent
#
# Usage:
#   ./setup.sh
#   curl -sL <raw-github-url>/setup.sh | bash
#

set -euo pipefail

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BOLD='\033[1m'
NC='\033[0m'

log()  { echo -e "${GREEN}[setup]${NC} $*"; }
warn() { echo -e "${YELLOW}[setup]${NC} $*"; }
fail() { echo -e "${RED}[setup]${NC} $*"; exit 1; }

# ---------------------------------------------------------------------------
# Detect project directory
# ---------------------------------------------------------------------------

if [[ -f "$(dirname "$0")/pyproject.toml" ]]; then
  PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
elif [[ -f "./pyproject.toml" ]]; then
  PROJECT_DIR="$(pwd)"
else
  fail "Run this script from the user-testing-agent directory."
fi

cd "$PROJECT_DIR"
log "Project directory: ${BOLD}$PROJECT_DIR${NC}"

# ---------------------------------------------------------------------------
# 1. Check Python
# ---------------------------------------------------------------------------

log "Checking Python..."
if command -v python3 &>/dev/null; then
  PYTHON_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
  PYTHON_MAJOR=$(echo "$PYTHON_VERSION" | cut -d. -f1)
  PYTHON_MINOR=$(echo "$PYTHON_VERSION" | cut -d. -f2)
  if [[ "$PYTHON_MAJOR" -lt 3 || ("$PYTHON_MAJOR" -eq 3 && "$PYTHON_MINOR" -lt 11) ]]; then
    fail "Python 3.11+ required (found $PYTHON_VERSION). Install from https://python.org"
  fi
  log "  Python $PYTHON_VERSION ✓"
else
  fail "Python 3 not found. Install from https://python.org"
fi

# ---------------------------------------------------------------------------
# 2. Check Claude Code
# ---------------------------------------------------------------------------

log "Checking Claude Code..."
if command -v claude &>/dev/null; then
  log "  Claude Code ✓"
else
  warn "  Claude Code not found."
  echo ""
  echo "  Install it from: https://docs.anthropic.com/en/docs/claude-code/overview"
  echo "  Then re-run this script."
  echo ""
  fail "Claude Code is required to run usability tests."
fi

# ---------------------------------------------------------------------------
# 3. Check Chrome extension
# ---------------------------------------------------------------------------

log "Checking Chrome integration..."
NATIVE_HOST_CONFIG="$HOME/Library/Application Support/Google/Chrome/NativeMessagingHosts/com.anthropic.claude_code_browser_extension.json"

if [[ -f "$NATIVE_HOST_CONFIG" ]]; then
  log "  Chrome native host ✓"
else
  warn "  Chrome extension not set up yet."
  echo ""
  echo -e "  The Chrome extension is what lets the agent see and control your browser."
  echo -e "  Follow these steps:"
  echo ""
  echo -e "  1. Install the Claude Code extension from the Chrome Web Store"
  echo -e "  2. Click the extension icon in Chrome and ${BOLD}sign in with the same"
  echo -e "     Claude account${NC} you used for Claude Code"
  echo -e "  3. Complete the onboarding flow and accept any permissions popups"
  echo -e "  4. Run ${BOLD}claude --chrome${NC} in your terminal to test the connection"
  echo ""
  echo -e "  ${YELLOW}The extension is finicky during first-time setup.${NC} If it doesn't"
  echo -e "  connect right away, try:"
  echo -e "    - Click the extension icon, close and reopen the panel"
  echo -e "    - Accept any permissions popups that appear"
  echo -e "    - If you have multiple Chrome profiles, click 'Connect' in the right one"
  echo -e "    - As a last resort, fully quit and reopen Chrome"
  echo ""
  echo -e "  Then re-run ${BOLD}./setup.sh${NC}"
  echo ""
fi

# ---------------------------------------------------------------------------
# 4. Install Python dependencies
# ---------------------------------------------------------------------------

log "Installing Python dependencies..."

if command -v uv &>/dev/null; then
  uv pip install -e . --quiet
elif command -v pipx &>/dev/null; then
  pipx install -e . --quiet 2>/dev/null || pipx install -e .
elif command -v pip3 &>/dev/null; then
  pip3 install -e . --quiet 2>/dev/null || pip3 install -e . --quiet --break-system-packages
elif command -v pip &>/dev/null; then
  pip install -e . --quiet 2>/dev/null || pip install -e . --quiet --break-system-packages
else
  python3 -m pip install -e . --quiet 2>/dev/null || python3 -m pip install -e . --quiet --break-system-packages
fi

log "  Dependencies installed ✓"

# ---------------------------------------------------------------------------
# 5. Create config from template if needed
# ---------------------------------------------------------------------------

CONFIG_FILE="$PROJECT_DIR/ux-agent.config.yaml"

if [[ ! -f "$CONFIG_FILE" ]]; then
  log "Creating config file..."
  cp "$PROJECT_DIR/ux-agent.config.example.yaml" "$CONFIG_FILE"
  log "  Created ux-agent.config.yaml from template"
else
  log "  Config file already exists ✓"
fi

# ---------------------------------------------------------------------------
# 6. Make bin/ux-test executable
# ---------------------------------------------------------------------------

chmod +x "$PROJECT_DIR/bin/ux-test" 2>/dev/null || true

# ---------------------------------------------------------------------------
# Done
# ---------------------------------------------------------------------------

echo ""
echo -e "${GREEN}${BOLD}Setup complete!${NC}"
echo ""
echo -e "Next steps:"
echo ""
echo -e "  1. Run ${BOLD}claude${NC} in this directory"
echo -e "  2. Type ${BOLD}/setup${NC} to configure your app URL and create your first test"
echo ""
echo -e "Or if you want to jump straight in:"
echo ""
echo -e "  1. Edit ${BOLD}ux-agent.config.yaml${NC} with your app's URL"
echo -e "  2. Run ${BOLD}claude --chrome --agent user-tester${NC}"
echo ""
