{ packageFor, home }:
{ config, lib, pkgs, ... }:
let cfg = config.programs.chat-workspaces;
in {
  options.programs.chat-workspaces = {
    enable = lib.mkEnableOption "the chat scratch workspace launcher";
    package = lib.mkOption {
      type = lib.types.package;
      default = packageFor pkgs.stdenv.hostPlatform.system;
      defaultText = lib.literalExpression "chat-workspaces.packages.\${pkgs.stdenv.hostPlatform.system}.default";
      description = "Package that provides the chat executable.";
    };
  };
  config = lib.mkIf cfg.enable (
    if home then { home.packages = [ cfg.package ]; }
    else { environment.systemPackages = [ cfg.package ]; }
  );
}
