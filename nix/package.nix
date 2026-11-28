{ stdenvNoCC, python3, usage, installShellFiles, lib }:
stdenvNoCC.mkDerivation {
  pname = "chat-workspaces";
  version = "0.1.0";
  src = ../src;
  nativeBuildInputs = [ installShellFiles ];
  dontBuild = true;
  installPhase = ''
    install -Dm644 chat.py "$out/libexec/chat"
    install -Dm644 chat.usage.kdl "$out/libexec/.chat.usage.kdl"
    mkdir -p "$out/bin"
    substitute launcher.sh "$out/bin/chat" \
      --replace-fail @shell@ "${stdenvNoCC.shell}" \
      --replace-fail @usage@ "${lib.getExe usage}" \
      --replace-fail @python@ "${lib.getExe python3}" \
      --replace-fail @script@ "$out/libexec/chat"
    chmod +x "$out/bin/chat"
    for shell in bash fish zsh; do
      ${lib.getExe usage} generate completion "$shell" chat \
        --file "$out/libexec/.chat.usage.kdl" --usage-bin "${lib.getExe usage}" > "chat.$shell"
      installShellCompletion --cmd chat "--$shell" "chat.$shell"
    done
  '';
  meta = {
    description = "Start terminal chat harnesses in private, persistent scratch workspaces";
    mainProgram = "chat";
    platforms = lib.platforms.unix;
  };
}
