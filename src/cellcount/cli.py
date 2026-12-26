"""One command per step, so every number in the README can be produced again."""

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="cellcount", description="Count blood cells.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("download", help="fetch the BCCD dataset (about 8 MB) into data/")
    commands.add_parser("split", help="find photos of the same field and divide the images")
    commands.add_parser("audit", help="measure what is missing or wrong in the labels")
    commands.add_parser("train", help="train the candidate classifier")
    evaluate = commands.add_parser("evaluate", help="score every method against the labels")
    evaluate.add_argument("--part", choices=("train", "val", "test"), default="val")
    commands.add_parser("sweep", help="how much the val scores depend on two chosen settings")
    commands.add_parser("explain", help='redraw the pictures of the "how it works" page')
    serve = commands.add_parser("serve", help="open the web interface")
    serve.add_argument("--port", type=int, default=8471)
    args = parser.parse_args()

    # Imported late so that `cellcount serve` does not wait for the training libraries.
    match args.command:
        case "download":
            from cellcount.dataset import download

            download()
        case "split":
            from cellcount.splits import write_split

            write_split()
        case "audit":
            from cellcount.audit import write_audit

            write_audit()
        case "train":
            from cellcount.train import train

            train()
        case "evaluate":
            from cellcount.evaluate import write_evaluation

            write_evaluation(args.part)
        case "sweep":
            from cellcount.sweep import write_sweep

            write_sweep()
        case "explain":
            from cellcount.explain import write_story

            write_story()
        case "serve":
            import uvicorn

            print(f"Open http://127.0.0.1:{args.port} in a browser. Ctrl+C stops the server.")
            uvicorn.run("cellcount.web.app:app", host="127.0.0.1", port=args.port)
