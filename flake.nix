{
    description = "A very basic flake";
    inputs = {
        flake-parts.url = "github:hercules-ci/flake-parts";
        nixpkgs.url = "https://channels.nixos.org/nixos-unstable/nixexprs.tar.zst";
    };
    outputs = { flake-parts, ... } @ inputs: flake-parts.lib.mkFlake { inherit inputs; } {
        perSystem = { config, self', inputs', pkgs, system, ... }: {
            devShells.default = pkgs.mkShell {
                nativeBuildInputs = with pkgs; [
                    nodejs_latest
                    playwright-driver.browsers
                ];
                shellHook = ''
                    export PLAYWRIGHT_BROWSERS_PATH=${pkgs.playwright-driver.browsers}
                    export PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS=true
                '';
            };
        };
        systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
    };
}
