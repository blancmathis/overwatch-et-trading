#!/bin/bash
# Simulations en direct (argent fictif) sur le Mac : A suiveur de tendance, E prudent, F trader graphique.
# Usage : scripts/simulation.sh start|stop|etat [A|E|F]     sans lettre : les trois
# start installe un LaunchAgent par bot, et un pour la mise à jour du site chaque heure.
# Ils repartent seuls après un redémarrage du Mac. start ne relance pas un bot déjà en marche.
set -euo pipefail

RACINE="$(cd "$(dirname "$0")/.." && pwd)"
SITE="local.bot-trading.carnet"
AGENTS="$HOME/Library/LaunchAgents"
DOMAINE="gui/$(id -u)"

# Règle NOM, STRATEGIE, CONFIGS, BASE et JOURNAL pour un bot. Les noms de A ne changent pas.
choisir() {
  CONFIGS=(user_data/config.json)
  case "$1" in
  A) NOM="local.bot-trading.simulation" STRATEGIE="TendanceA" ;;
  E) NOM="local.bot-trading.simulation-E" STRATEGIE="PrudentE" ;;
  F) NOM="local.bot-trading.simulation-F" STRATEGIE="TraderF" ;;
  esac
  [ "$1" = A ] || CONFIGS+=(user_data/config_poches.json)
  BASE="$RACINE/data/simulation_$1.db"
  JOURNAL="$RACINE/logs/simulation_$1.log"
}

# Installe un LaunchAgent lu sur l'entrée. Déjà chargé et inchangé : on n'y touche pas.
installer() {
  local nom="$1" plist="$AGENTS/$1.plist" neuf
  neuf="$(mktemp)"
  cat > "$neuf"
  plutil -lint "$neuf" >/dev/null
  if cmp -s "$neuf" "$plist" && launchctl print "$DOMAINE/$nom" >/dev/null 2>&1; then
    rm -f "$neuf"
    echo "$nom : déjà en place, laissé tel quel."
    return
  fi
  mv "$neuf" "$plist"
  chmod 644 "$plist"
  launchctl bootout "$DOMAINE/$nom" 2>/dev/null && sleep 3 || true
  launchctl bootstrap "$DOMAINE" "$plist"
  echo "$nom : lancé."
}

retirer() {
  launchctl bootout "$DOMAINE/$1" 2>/dev/null || true
  rm -f "$AGENTS/$1.plist"
}

# Garde-fou : jamais d'argent réel depuis ce script. Vérifie la configuration fusionnée du bot.
verifier() {
  "$RACINE/.venv/bin/python" - "${CONFIGS[@]/#/$RACINE/}" <<'PY'
import json, sys
c = {}
for chemin in sys.argv[1:]:
    neuf = json.load(open(chemin))
    c |= neuf | {"exchange": c.get("exchange", {}) | neuf.get("exchange", {})}
secrets = {"key", "secret", "password", "uid", "walletAddress", "privateKey"} & {
    k for k, v in c["exchange"].items() if v
}
if c.get("dry_run") is not True or secrets:
    sys.exit("Refus : la configuration n'est pas en simulation sans clé.")
PY
}

lancer_bot() {
  local options="" c
  for c in "${CONFIGS[@]}"; do
    options+="
    <string>--config</string><string>$c</string>"
  done
  installer "$NOM" <<XML
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$NOM</string>
  <key>ProgramArguments</key><array>
    <string>$RACINE/.venv/bin/freqtrade</string><string>trade</string>
    <string>--dry-run</string>$options
    <string>--userdir</string><string>user_data</string>
    <string>--strategy</string><string>$STRATEGIE</string>
    <string>--db-url</string><string>sqlite:///$BASE</string>
    <string>--logfile</string><string>$JOURNAL</string>
  </array>
  <key>WorkingDirectory</key><string>$RACINE</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>60</integer>
  <key>StandardOutPath</key><string>/dev/null</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/$NOM.err.log</string>
</dict></plist>
XML
}

BOTS="${2:-A E F}"
case "$BOTS" in "A E F" | A | E | F) ;; *) sed -n '2,5p' "$0"; exit 1 ;; esac

case "${1:-}" in
start)
  # Tout vérifier avant d'installer quoi que ce soit.
  for bot in $BOTS; do choisir "$bot"; verifier; done
  mkdir -p "$RACINE/data" "$RACINE/logs" "$AGENTS"
  for bot in $BOTS; do choisir "$bot"; lancer_bot; done
  installer "$SITE" <<XML
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$SITE</string>
  <key>ProgramArguments</key><array>
    <string>$RACINE/.venv/bin/python</string><string>scripts/site.py</string>
  </array>
  <key>WorkingDirectory</key><string>$RACINE</string>
  <key>RunAtLoad</key><true/>
  <key>StartInterval</key><integer>3600</integer>
  <key>ProcessType</key><string>Background</string>
  <key>StandardOutPath</key><string>/dev/null</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/$SITE.err.log</string>
</dict></plist>
XML
  echo "Simulation en marche ($BOTS). Le site se met à jour chaque heure : $RACINE/site/index.html"
  ;;
stop)
  # Le site continue tant qu'il reste un bot.
  [ -n "${2:-}" ] || retirer "$SITE"
  for bot in $BOTS; do
    choisir "$bot"
    retirer "$NOM"
    echo "$bot arrêté. Les trades restent dans $BASE."
  done
  ;;
etat)
  for bot in $BOTS; do
    choisir "$bot"
    echo "$bot ($STRATEGIE) :"
    launchctl print "$DOMAINE/$NOM" 2>/dev/null | grep -E '^	(state|pid|last exit code) =' || echo "Simulation arrêtée."
    if [ -f "$BASE" ]; then
      sqlite3 -readonly -header -column "$BASE" "select pair, is_open, open_date, open_rate, stake_amount, enter_tag, close_date, close_profit_abs, exit_reason from trades order by id"
    fi
  done
  echo "Mise à jour du site :"
  launchctl print "$DOMAINE/$SITE" 2>/dev/null | grep -E '^	(state|runs|last exit code) =' || echo "Pas installée."
  ;;
*) sed -n '2,5p' "$0"; exit 1 ;;
esac
