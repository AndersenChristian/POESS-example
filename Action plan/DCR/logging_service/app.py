from flask import Flask, request, jsonify
from datetime import datetime, timezone
from pathlib import Path
import json
import xml.etree.ElementTree as ET

app = Flask(__name__)

XES_DIR = Path("/XES")
XES_DIR.mkdir(parents=True, exist_ok=True)

EVENT_STORE = XES_DIR / "events.json"
XES_FILE = XES_DIR / "process_log.xes"


def build_event_label_map() -> dict[str, str]:
    return {
        "ArriveOnScene": "Arrive on scene",
        "SurveyForFire": "Survey for fire",
        "IdentifySpreadingPaths": "Identify spreading paths",
        "ChangeInWindDirection": "Change in wind direction",
        "Humidity": "Change in humidity (crosses 15%)",
        "BreachesControlLine": "Breaches control line",
        "OccursBehindCrew": "Occurs behind crew",
        "EvacuateCrewToSafeZone": "Evacuate crew to safe zone",
        "FlameHeight": "Change in flame height",
        "StopDirectAttack": "Stop Direct Attack",
        "StopIndirectAttack": "Stop Indirect Attack",
        "DrawUnitsOnMap": "Draw units on map",
        "DistanceToFire": "Establish Safe zones",
        "EstablishEscapeRoutes": "Establish Escape routes",
        "EstablishSecureCommunicationSystem": "Establish secure communication system",
        "EstablishAnchorPoint": "Establish Anchor point",
        "EstablishLookouts": "Establish lookouts",
        "SetupSensors": "Setup Sensors",
        "ConductRiskAssessment": "Conduct risk assessment",
        "DefineMMI": "Define MMI",
        "ChooseAttackMethod": "Choose attack method",
        "InitiateIndirectAttack": "Initiate Indirect attack",
        "EstablishControlLine": "Establish control line",
        "InitiateDirectAttack": "Initiate direct attack",
        "DirectAttackBecomesSafe": "DirectAttackBecomesSafe",
    }


EVENT_LABELS = build_event_label_map()


def resolve_event_label(event_name: str) -> str:
    return EVENT_LABELS.get(event_name, event_name)


def normalize_event_payload(data):
    payload = data["event"] if isinstance(data.get("event"), dict) else data
    payload_data = payload.get("payload") or {}
    if isinstance(payload_data, str):
        payload_data = json.loads(payload_data)

    return {
        "case_id": str(payload["case_id"]),
        "event": str(payload["event"]),
        "timestamp": str(payload.get("timestamp") or datetime.now(timezone.utc).isoformat()),
        "role": str(payload.get("role") or "system"),
        "error": str(payload.get("error") or ""),
        "payload": payload_data,
    }


def build_xes(events):
    root = ET.Element(
        "log",
        {
            "xes.version": "2.0",
            "xes.features": "nested-attributes",
            "openxes.version": "1.0RC7",
        },
    )

    ET.SubElement(root, "extension", {"name": "concept", "prefix": "concept", "uri": "http://www.xes-standard.org/concept.xesext"})
    ET.SubElement(root, "extension", {"name": "time", "prefix": "time", "uri": "http://www.xes-standard.org/time.xesext"})
    ET.SubElement(root, "extension", {"name": "org", "prefix": "org", "uri": "http://www.xes-standard.org/org.xesext"})

    global_trace = ET.SubElement(root, "global", {"scope": "trace"})
    ET.SubElement(global_trace, "string", {"key": "concept:name", "value": "name"})

    global_event = ET.SubElement(root, "global", {"scope": "event"})
    ET.SubElement(global_event, "string", {"key": "concept:name", "value": "name"})
    ET.SubElement(global_event, "date", {"key": "time:timestamp", "value": "2024-01-01T00:00:00.000+00:00"})
    ET.SubElement(global_event, "string", {"key": "org:resource", "value": "resource"})

    ET.SubElement(root, "classifier", {"name": "Event Name", "keys": "concept:name"})

    grouped = {}
    for event in events:
        grouped.setdefault(event["case_id"], []).append(event)

    for case_id, case_events in grouped.items():
        trace = ET.SubElement(root, "trace")
        ET.SubElement(trace, "string", {"key": "concept:name", "value": case_id})

        for event in case_events:
            event_el = ET.SubElement(trace, "event")
            raw_event = event["event"]
            ET.SubElement(event_el, "string", {"key": "concept:name", "value": resolve_event_label(raw_event)})
            ET.SubElement(event_el, "string", {"key": "event_id", "value": raw_event})
            ET.SubElement(event_el, "date", {"key": "time:timestamp", "value": event["timestamp"]})
            ET.SubElement(event_el, "string", {"key": "org:resource", "value": event["role"]})
            ET.SubElement(event_el, "string", {"key": "case_id", "value": case_id})

            if event["error"]:
                ET.SubElement(event_el, "string", {"key": "error", "value": event["error"]})

            for key, value in event["payload"].items():
                if value is not None:
                    ET.SubElement(event_el, "string", {"key": f"payload:{key}", "value": str(value)})

    ET.indent(root)
    ET.ElementTree(root).write(XES_FILE, encoding="utf-8", xml_declaration=True)


@app.route("/log", methods=["POST"])
def log_event():
    event = normalize_event_payload(request.get_json())
    events = json.loads(EVENT_STORE.read_text(encoding="utf-8")) if EVENT_STORE.exists() else []
    events.append(event)
    EVENT_STORE.write_text(json.dumps(events, indent=2), encoding="utf-8")
    build_xes(events)

    print(f"[XES] Logged event={event['event']} case_id={event['case_id']} ts={event['timestamp']}", flush=True)
    return jsonify({"status": "logged", "xes_file": str(XES_FILE)}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5010, threaded=False)
