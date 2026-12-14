import os
import re
import base64
import requests

DCR_API_BASE = "https://repository.dcrgraphs.net/api"
DCR_GRAPH_ID = os.getenv("DCR_GRAPH_ID")
USERNAME = os.getenv("DCR_USERNAME")
PASSWORD = os.getenv("DCR_PASSWORD")

b64_auth = base64.b64encode(f"{USERNAME}:{PASSWORD}".encode()).decode()

HEADERS = {
    "Authorization": f"Basic {b64_auth}",
    "Accept": "application/xml",
    "Content-Type": "application/json",
}

DATA_EVENT_TYPES = {
    "Humidity": "int",
    "FlameHeight": "float",
    "DistanceToFire": "float",
}


def build_scenario_payload(xml_log):
    return {
        "log": xml_log,
        "dcrLog": xml_log,
        "xmlLog": xml_log,
        "dcrXmlLog": xml_log,
        "logXml": xml_log,
        "dcrLogXml": xml_log,
    }


def create_case(incident_id=None):
    r = requests.post(
        f"{DCR_API_BASE}/graphs/{DCR_GRAPH_ID}/sims",
        headers=HEADERS,
        auth=(USERNAME, PASSWORD),
        json={},
    )
    case_id = r.headers["simulationID"]
    title = incident_id or f"Incident-{case_id}"
    init_log = f'<log><trace id="{case_id}" title="{title}" type="Required" isAccepting="true" isScenario="true" /></log>'
    requests.post(
        f"{DCR_API_BASE}/graphs/{DCR_GRAPH_ID}/sims/{case_id}",
        headers=HEADERS,
        auth=(USERNAME, PASSWORD),
        json=build_scenario_payload(init_log),
    )
    print(f"[CreateCase] case_id={case_id} (title={title})")
    return case_id


def get_enabled_events(case_id):
    r = requests.get(
        f"{DCR_API_BASE}/graphs/{DCR_GRAPH_ID}/sims/{case_id}/events",
        headers=HEADERS,
        auth=(USERNAME, PASSWORD),
    )
    xml = r.text.replace('\\"', '"')
    events = re.findall(r'<event[^>]*id="([^"]+)"[^>]*enabled="true"[^>]*>', xml, flags=re.IGNORECASE)
    print(f"[GetEnabledEvents] case_id={case_id} events={events}")
    return events


def execute_event(case_id, event_id, data=None, value=None):
    data = data or {}
    if event_id in DATA_EVENT_TYPES and value not in (None, ""):
        var_type = DATA_EVENT_TYPES[event_id]
        data = {
            "DataXML": f'<globalStore><variable id="{event_id}" value="{value}" isNull="false" type="{var_type}" /></globalStore>'
        }

    r = requests.post(
        f"{DCR_API_BASE}/graphs/{DCR_GRAPH_ID}/sims/{case_id}/events/{event_id}",
        headers=HEADERS,
        auth=(USERNAME, PASSWORD),
        json=data,
    )

    # append rejected events to the scenario trace too
    if r.status_code not in (200, 201, 204):
        r_scen = requests.get(
            f"{DCR_API_BASE}/graphs/{DCR_GRAPH_ID}/sims?isScenario=true",
            headers=HEADERS,
            auth=(USERNAME, PASSWORD),
        )
        m = re.search(rf'(<trace id="{case_id}"[^>]*>)(.*?)(</trace>)', r_scen.text, re.DOTALL)
        if m:
            wrapped = f'<log>{m.group(1)}{m.group(2)}<event id="{event_id}" />{m.group(3)}</log>'
            requests.post(
                f"{DCR_API_BASE}/graphs/{DCR_GRAPH_ID}/sims/{case_id}",
                headers=HEADERS,
                auth=(USERNAME, PASSWORD),
                json=build_scenario_payload(wrapped),
            )
        return {"error": True, "message": f"DCR returned {r.status_code}: {r.text}", "enabledEvents": []}

    return {"error": False, "message": "", "enabledEvents": []}
