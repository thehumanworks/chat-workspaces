{
  description = "Private scratch workspaces for terminal chat harnesses";
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";
    home-manager = {
      url = "github:nix-community/home-manager";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs = { self, nixpkgs, home-manager }:
    let
      inherit (nixpkgs) lib;
      each = lib.genAttrs [ "x86_64-linux" "aarch64-linux" "aarch64-darwin" ];
      packageFor = system: self.packages.${system}.default;
    in {
      packages = each (system: {
        default = nixpkgs.legacyPackages.${system}.callPackage ./nix/package.nix {};
      });
      homeManagerModules.default = import ./nix/module.nix { inherit packageFor; home = true; };
      nixosModules.default = import ./nix/module.nix { inherit packageFor; home = false; };

      checks = each (system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          pkg = packageFor system;
          hm = home-manager.lib.homeManagerConfiguration {
            inherit pkgs;
            modules = [ self.homeManagerModules.default {
              home.username = "test";
              home.homeDirectory = if pkgs.stdenv.hostPlatform.isDarwin then "/Users/test" else "/home/test";
              home.stateVersion = "25.05";
              programs.chat-workspaces.enable = true;
            } ];
          };
          os = lib.nixosSystem {
            inherit system;
            modules = [ self.nixosModules.default { programs.chat-workspaces.enable = true; system.stateVersion = "26.11"; } ];
          };
        in {
          lifecycle = pkgs.runCommand "chat-workspaces-tests" { nativeBuildInputs = [ pkg pkgs.python3 ]; } ''
            export HOME="$TMPDIR/home"
            mkdir -p "$HOME"
            python3 ${./tests/test_cli.py}
            touch "$out"
          '';
          modules = assert builtins.elem pkg hm.config.home.packages;
            assert pkgs.stdenv.hostPlatform.isDarwin || builtins.elem pkg os.config.environment.systemPackages;
            pkgs.runCommand "chat-workspaces-module-check" {} "touch $out";
        });
    };
}
