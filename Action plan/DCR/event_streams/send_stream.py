import argparse
import json
import os
import time
from pathlib import Path
from urllib.request import Request, urlopen


def resolve_stream_target(base_url, event):
    root = base_url.rsplit("/", 1)[0]
    if "humidity" in event:
        return f"{root}/humidity", f"humidity={event['humidity']}%", {
            "incident_id": event["incident_id"],
            "humidity": int(event["humidity"]),
        }
    if "wind_direction" in event:
        direction = float(event["wind_direction"]) % 360.0
        return f"{root}/wind", f"wind_direction={direction:g} deg", {
            "incident_id": event["incident_id"],
            "wind_direction": direction,
        }

    action = event["action"]
    val = str(event.get("value", ""))
    label = f"{action} (value={val})" if val else action
    return f"{root}/actor", label, {
        "incident_id": event["incident_id"],
        "action": action,
        "value": val,
    }


def load_events(path):
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def send_event(url, payload, timeout):
    body = json.dumps(payload).encode("utf-8")
    req = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=timeout) as response:
        return response.status, response.read().decode("utf-8")


def parse_args():
    parser = argparse.ArgumentParser(description="Send a JSON/JSONL event stream to Siddhi.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--url", default=os.getenv("SIDDHI_URL", "http://localhost:7071/actor"))
    parser.add_argument("--delay", type=float, default=0.6)
    parser.add_argument("--timeout", type=float, default=10.0)
    return parser.parse_args()


def main():
    args = parse_args()
    events = load_events(args.file)
    total = len(events)
    print(f"Loaded {total} event(s) from {args.file}")

    for index, event in enumerate(events, start=1):
        incident_id = event["incident_id"]
        target_url, label, payload = resolve_stream_target(args.url, event)
        status, response = send_event(target_url, payload, args.timeout)
        print(f"[{index}/{total}] {label} ({incident_id}) -> {target_url} [HTTP {status}] {response}")

        if index < total and args.delay:
            # wait for case creation on ArriveOnScene
            sleep_time = max(args.delay, 2.5) if event.get("action") == "ArriveOnScene" else args.delay
            time.sleep(sleep_time)


if __name__ == "__main__":
    main()
