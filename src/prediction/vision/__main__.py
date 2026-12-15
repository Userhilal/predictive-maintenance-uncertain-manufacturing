"""Offline command line. Query bytes from stdin, or render a built-in fixture."""
import argparse
import json
import sys
from .inference import Predictor
from .fixtures import SCOPE, render


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model",required=True)
    parser.add_argument("--bank",required=True)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--demo",action="store_true")
    parser.add_argument("--top-k",type=int,default=3,choices=range(1,51))
    args = parser.parse_args()
    try:
        predictor = Predictor(args.model,args.bank,args.pin,scope=SCOPE if args.demo else None)
        image = render(1000) if args.demo else sys.stdin.buffer.read(12_000_001)
        print(json.dumps(predictor.predict(image,args.top_k),allow_nan=False))
    except (ValueError,OSError) as error:
        parser.error(str(error))


if __name__=="__main__":
    main()
