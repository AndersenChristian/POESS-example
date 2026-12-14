from flask import Flask, request, jsonify
import json
import requests
from datetime import datetime, timezone
from dcr_helper import create_case, execute_event, get_enabled_events

app = Flask(__name__)

SIDDHI_CALLBACK_URL = "http://siddhi:7072/middleman"


def send_callback_to_siddhi(incident_id, case_id, event_name, dcr_result, value=None):
    payload_dict = {
        "enabledEvents": dcr_result.get("enabledEvents", []),
        "status": "error" if dcr_result.get("error") else "success",
    }
    if value not in (None, ""):
        payload_dict["value"] = value

    payload = {
        "incident_id": incident_id,
        "case_id": case_id,
        "event": event_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "role": "microservice",
        "payload": json.dumps(payload_dict),
        "error": dcr_result["message"] if dcr_result.get("error") else "",
    }
    requests.post(SIDDHI_CALLBACK_URL, json=payload)


def process_event(incident_id, case_id, event_name, data=None, value=None):
    dcr_result = execute_event(case_id, event_name, data=data, value=value)
    dcr_result["enabledEvents"] = get_enabled_events(case_id)
    send_callback_to_siddhi(incident_id, case_id, event_name, dcr_result, value=value)
    return jsonify({"status": "ok"})


@app.route("/InitIncidentOut", methods=["POST"])
def init_incident():
    data = request.json
    item = data[0] if isinstance(data, list) else data
    evt = item["event"]
    incident_id = evt["incident_id"]
    action = evt.get("action") or "ArriveOnScene"

    print(f"[InitIncident] incident_id={incident_id}, action={action}")
    case_id = create_case(incident_id)
    return process_event(incident_id, case_id, action, data=evt.get("payload", {}), value=evt.get("value"))


@app.route("/ExecuteEventOut", methods=["POST"])
def execute_event_route():
    data = request.json
    items = data if isinstance(data, list) else [data]
    for item in items:
        evt = item["event"]
        print(f"[ExecuteEvent] incident_id={evt['incident_id']}, action={evt['action']}, value={evt.get('value')}")
        process_event(evt["incident_id"], evt["case_id"], evt["action"], data=evt.get("payload", {}), value=evt.get("value"))
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, threaded=False)
