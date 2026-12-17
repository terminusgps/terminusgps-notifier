{
    description = "A flake that allows developers to execute end-to-end Playwright tests";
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
                    export UV_PYTHON_PREFERENCE=only-managed
                    export DJANGO_ALLOW_ASYNC_UNSAFE=true
                '';
            };
        };
        systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
    };
}
