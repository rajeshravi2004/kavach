"""Command line: python -m kavach <command>

Pipeline, in order (credits in brackets):
  estimate                        price synthetic data, check model id        [free]
  real-download                   fetch the real labelled SMS source          [free]
  real-eval-sets                  build held-out real test + validation sets  [free]
  generate --split synthetic_test --yes    250 code-mixed rows, per bucket    [25]
  generate --split synthetic_train --yes   1,250 rows, per bucket             [125]
  label-check --set synthetic_train        large model re-checks verdicts     [<1]
  label-check --set synthetic_extra                                           [<1]
  real-label                      label real training rows (large model)      [<1]
  build-train                     merge + de-duplicate + leak check           [free]
  audit --set train_combined      quality report for any data file            [free]
  upload                          upload the training file (raw, trainable)   [free]
  train --yes                     one AutoScientist run                       [see app]
  status                          recorded jobs and their live status         [free]
  download                        fetch the trained LoRA adapter              [free]
  evaluate --set test_real        base vs fine-tuned vs large hosted model    [<1 for hosted]
  report --set test_real          combined results table from saved scores    [free]
  rescore --set test_real         recompute scores from saved predictions     [free]
  predict "message"               classify one message
  publish --target hf|kaggle|kaggle-notebook --yes [--public]   upload data + model (private by default)
"""
import argparse

from . import label_check, real_data, synthetic, training, training_set
from .api import State, get_client, to_json
from .config import BASE_MODEL, TEST_SETS
from .dataset import audit
from .predictors import SYSTEMS, make_predictor
from .schema import build_prompt


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kavach", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("estimate")
    sub.add_parser("real-download")
    sub.add_parser("real-eval-sets")
    sub.add_parser("real-label")
    sub.add_parser("build-train")
    sub.add_parser("upload")
    sub.add_parser("status")
    sub.add_parser("download")

    gen = sub.add_parser("generate")
    gen.add_argument("--split", choices=["synthetic_train", "synthetic_test"], required=True)
    gen.add_argument("--yes", action="store_true", help="confirm spending credits")

    aud = sub.add_parser("audit")
    aud.add_argument("--set", default="train_combined", help="file name in data/")
    aud.add_argument("--samples", type=int, default=8)

    chk = sub.add_parser("label-check")
    chk.add_argument("--set", required=True, help="synthetic file in data/ to re-check")

    trn = sub.add_parser("train")
    trn.add_argument("--yes", action="store_true", help="confirm spending credits")

    ev = sub.add_parser("evaluate")
    ev.add_argument("--set", default="test_real", help=f"test file in data/ ({', '.join(TEST_SETS)}, sample)")
    ev.add_argument("--systems", default=",".join(SYSTEMS), help=f"comma list of {SYSTEMS}")
    ev.add_argument("--limit", type=int, help="only the first N rows")

    rep = sub.add_parser("report")
    rep.add_argument("--set", default="test_real")
    res = sub.add_parser("rescore")
    res.add_argument("--set", default="test_real")

    pr = sub.add_parser("predict")
    pr.add_argument("message")
    pr.add_argument("--sender", default="unknown")
    pr.add_argument("--channel", default="SMS", choices=["SMS", "WhatsApp"])
    pr.add_argument("--system", default="finetuned", choices=SYSTEMS)
    pub = sub.add_parser("publish")
    pub.add_argument("--target", choices=["hf", "kaggle", "kaggle-notebook"], required=True)
    pub.add_argument("--yes", action="store_true", help="confirm uploading")
    pub.add_argument("--public", action="store_true", help="make it public (default: private)")
    return parser


def main() -> None:
    args = _parser().parse_args()
    state = State()
    cmd = args.command

    if cmd == "estimate":
        synthetic.estimate(get_client(), BASE_MODEL)
    elif cmd == "real-download":
        real_data.download_source()
    elif cmd == "real-eval-sets":
        real_data.build_eval_sets()
    elif cmd == "real-label":
        real_data.label_train(get_client())
    elif cmd == "generate":
        synthetic.generate(get_client(), state, args.split, args.yes)
    elif cmd == "label-check":
        label_check.check(get_client(), args.set)
    elif cmd == "build-train":
        training_set.build()
    elif cmd == "audit":
        audit(args.set, args.samples, full_labels=args.set not in ("test_real", "val_real"))
    elif cmd == "upload":
        training_set.upload(get_client(), state)
    elif cmd == "train":
        training.train(get_client(), state, args.yes)
    elif cmd == "status":
        _status(state)
    elif cmd == "download":
        training.download(get_client(), state)
    elif cmd == "evaluate":
        from .evaluation import evaluate

        systems = args.systems.split(",")
        evaluate(systems, args.set, get_client() if "hosted" in systems else None, args.limit)
    elif cmd == "publish":
        from . import publish

        if not args.yes:
            raise SystemExit("publish uploads files to your account. Re-run with --yes.")
        targets = {"hf": publish.hugging_face, "kaggle": publish.kaggle_dataset,
                   "kaggle-notebook": publish.kaggle_notebook}
        targets[args.target](args.public)
    elif cmd == "report":
        from .evaluation import report

        report(args.set)
    elif cmd == "rescore":
        from .evaluation import rescore

        rescore(args.set)
    elif cmd == "predict":
        predict = make_predictor(args.system, get_client() if args.system == "hosted" else None)
        print(predict([build_prompt(args.message, args.channel, args.sender)])[0])


def _status(state: State) -> None:
    recorded = state.all()
    print(to_json(recorded) if recorded else "No jobs recorded yet.")
    if not recorded:
        return
    client = get_client()
    for key, value in recorded.items():
        if key.startswith("dataset.") and value.get("id"):
            record = client.datasets.get(value["id"])
            print(f"{key}: {record.status}, {record.row_count} rows")
    for key in [k for k in recorded if k.startswith("run.")]:
        run = client.autoscientist.get(recorded[key]["id"])
        print(f"{key}: {run.status}, iteration {run.iterations_completed}/{run.max_iterations}, "
              f"best win rate {run.best_win_rate}")


if __name__ == "__main__":
    main()
