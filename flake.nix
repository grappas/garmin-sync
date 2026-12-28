{
  description = "Garmin → Zwift: dev environment";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAll = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      devShells = forAll (pkgs: {
        default = pkgs.mkShell {
          packages = [
            (pkgs.python3.withPackages (ps: [ ps.tkinter ]))
            pkgs.kdePackages.kde-cli-tools # kioclient: MTP devices (KDE)
            pkgs.glib # gio: MTP devices (GNOME/gvfs)
          ];
          shellHook = ''
            echo "garmin-sync: python3 garmin_sync.py  |  ./build-linux.sh"
          '';
        };
      });
    };
}
