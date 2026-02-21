"""
Launch the Real Estate Assistant API.

Usage:
    python run_api.py              # Default: localhost:8000
    python run_api.py --port 3000  # Custom port
    python run_api.py --host 0.0.0.0  # Allow external access

The API will be available at:
    - Frontend: http://localhost:8000
    - API Docs: http://localhost:8000/api/docs
    - Health:   http://localhost:8000/api/health
"""

import argparse
import uvicorn
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def main():
    parser = argparse.ArgumentParser(description="Run Real Estate Assistant API")
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host to bind to (default: 127.0.0.1)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to listen on (default: 8000)"
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        default=True,
        help="Enable auto-reload for development"
    )
    parser.add_argument(
        "--no-reload",
        action="store_true",
        help="Disable auto-reload"
    )

    args = parser.parse_args()

    reload = args.reload and not args.no_reload

    print("=" * 50)
    print("Real Estate Assistant API")
    print("=" * 50)
    print(f"\nStarting server...")
    print(f"  Host: {args.host}")
    print(f"  Port: {args.port}")
    print(f"  Reload: {reload}")
    print(f"\nEndpoints:")
    print(f"  Frontend: http://{args.host}:{args.port}/")
    print(f"  API Docs: http://{args.host}:{args.port}/api/docs")
    print(f"  Health:   http://{args.host}:{args.port}/api/health")
    print(f"\nPress Ctrl+C to stop\n")

    uvicorn.run(
        "api.main:app",
        host=args.host,
        port=args.port,
        reload=reload
    )


if __name__ == "__main__":
    main()
