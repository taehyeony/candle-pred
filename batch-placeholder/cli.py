import argparse


def main():
    parser = argparse.ArgumentParser(
        description="임시 Batch CLI입니다. 실제 배치 작업은 수행하지 않습니다."
    )
    parser.add_argument("command", choices=("crawler", "predictor", "daily"))
    args = parser.parse_args()
    print(f"임시 명령 '{args.command}' 실행을 확인했습니다. 실제 파이프라인 작업은 수행되지 않았습니다.")


if __name__ == "__main__":
    main()
