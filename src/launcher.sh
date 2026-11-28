#!@shell@
# Harness flags (including --help) belong only to the harness. Do not let
# Usage consume, quote or reassemble any part of that argument vector.
if [ "$#" -eq 0 ]; then
  set -- --help
elif [ "$1" = help ]; then
  shift
  exec @usage@ exec "@python@ -I" @script@ "$@" --help
fi
case "${1-}" in
  codex|cursor-agent|agent|pi|claude) exec @python@ -I @script@ "$@" ;;
  *) exec @usage@ exec "@python@ -I" @script@ "$@" ;;
esac
