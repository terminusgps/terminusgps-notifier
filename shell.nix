let
    nixpkgs = fetchTarball "https://github.com/NixOS/nixpkgs/tarball/nixos-26.05";
    pkgs = import nixpkgs { config = {}; overlays = []; };
in
pkgs.mkShellNoCC {
    packages = with pkgs; [
        uv
        python314
    ];
    env = {
        DB_HOST="127.0.0.1";
        DJANGO_SETTINGS_MODULE="src.settings.prod";
        UV_PYTHON = pkgs.python314.interpreter;
    };
    shellHook = ''
        echo "Starting SSH tunnel to terminusgps-notifications-db..."
        ssh -i "$HOME/terminusgps-notifier-web-server.pem" \
            -N -f \
            -o StrictHostKeyChecking=no \
            -o ExitOnForwardFailure=yes \
            -L 5432:terminusgps-notifications-db.cl0u0gis0s3x.us-east-1.rds.amazonaws.com:5432 ubuntu@ec2-13-221-47-12.compute-1.amazonaws.com
        echo "Tunnel established. Django will connect via 127.0.0.1:5432"
        cleanup() {
            echo "Closing SSH tunnel..."
            pkill -f "5432:terminusgps-notifications-db.cl0u0gis0s3x.us-east-1.rds.amazonaws.com:5432"
        }
        trap cleanup EXIT
    '';
}
