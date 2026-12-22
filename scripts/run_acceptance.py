"""Run the 16 Manufacturing and 15 SCANIA acceptance scenarios over HTTP.

Selection rules are fixed here, before any result is seen. A scenario whose condition never
occurs is recorded as NOT_OBSERVED. A PASSED status describes the software. Whether the answers
agree with the recorded labels is counted apart, under "agreement_with_labels". Vehicle and picture identifiers stay out of the evidence.

    python -m scripts.run_acceptance --vision-archive archive.zip
"""
import argparse
import http.client
import io
import json
import secrets
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

import numpy as np

from dashboard.server import DashboardServer, load_platform
from src import registry
from src.integration.evidence import Evidence
from src.integration.vision import Vision
from src.manufacturing.predict import shown
from src.store import Store

OUTPUT = Path(__file__).resolve().parents[1] / "docs/acceptance/platform_acceptance.json"


class Client:
    def __init__(self, server):
        self.server, self.cookie = server, None

    def __call__(self, path, payload=None, raw=None, media="application/json"):
        connection = http.client.HTTPConnection(self.server.authority, timeout=60)
        body = raw if raw is not None else None if payload is None else json.dumps(payload)
        headers = {"Content-Type": media} | ({"Cookie": self.cookie} if self.cookie else {})
        try:
            connection.request("GET" if body is None else "POST", path, body, headers)
            response = connection.getresponse()
            data = response.read()
            if cookie := response.getheader("Set-Cookie"):
                self.cookie = cookie.split(";")[0]
            return response.status, json.loads(data) if "json" in response.getheader("Content-Type") else data.decode()
        finally:
            connection.close()

    def ok(self, *args, **kwargs):
        status, body = self(*args, **kwargs)
        if status != 200:
            raise RuntimeError(f"{args[0]} returned {status}: {body}")
        return body


def serve(platform):
    server = DashboardServer(0, Evidence(), platform=platform)
    Thread(target=server.serve_forever, daemon=True).start()
    return server


def modes(prediction):
    return {row["mode"]: {"status": row["status"], "score": row["score"]} for row in prediction["modes"]}


def held_out_pictures(platform):
    """Every held-out test picture in SHA-256 order, inspected once without the sensitivity map."""
    from PIL import Image, ImageOps

    vision, rows = platform.vision, []
    with ZipFile(vision.archive) as archive:
        for digest in sorted(platform.inspector.package["data"]["test_image_sha256"]):
            reference = vision.catalog_ids[digest]
            with Image.open(io.BytesIO(archive.read(reference))) as image:
                result = platform.inspector.inspect(ImageOps.exif_transpose(image), sensitivity=False)
            rows.append({"id": digest, "folder": reference.split("/")[-2], "status": result["status"],
                         "label": result["label"]})
    return rows


def manufacturing(call, platform, record):
    from src.manufacturing import ai4i_data

    held = ai4i_data.load()["validation"]
    order = np.argsort(held["udi"])
    counts = held["labels"].sum(axis=1)

    def row(mask):
        index = next(i for i in order if mask[i])
        return ({"product_type": str(held["type"][index]),
                 **dict(zip(ai4i_data.FIELDS, held["values"][index].tolist(), strict=True))},
                {"udi": int(held["udi"][index]),
                 "recorded": [m for i, m in enumerate(ai4i_data.MODES) if held["labels"][index, i]]})

    def predict(readings):
        return call.ok("/api/manufacturing/predict", {"record": readings})

    def outcome(diagnosis, truth):
        found = diagnosis["prediction"]["detected"]
        return {**truth, "status": diagnosis["prediction"]["status"], "predicted": found, "modes": modes(diagnosis["prediction"]),
                "matches_benchmark": found == truth["recorded"]}

    readings, truth = row(counts == 0)
    normal = predict(readings)
    result = outcome(normal, truth)
    record("M1", "Observation without a predicted failure", "Validation row with the lowest UDI and no recorded failure",
           normal["prediction"]["status"] == "NO_FAILURE_DETECTED", result)

    single = {}
    for i, mode in enumerate(ai4i_data.MODES[:4]):
        readings, truth = row((counts == 1) & (held["labels"][:, i] == 1))
        single[mode] = (readings, outcome(predict(readings), truth))
    hits = [mode for mode, (_, item) in single.items() if item["matches_benchmark"]]
    record("M2", "Valid single-failure prediction", "Lowest-UDI Validation row for each single recorded failure",
           bool(hits), {"correct": hits, "missed": [m for m in single if m not in hits],
                        "cases": {mode: item for mode, (_, item) in single.items()}})

    multiple = [i for i in order if counts[i] > 1]
    cases = [outcome(predict(readings), truth) for readings, truth in
             (row(np.arange(len(counts)) == i) for i in multiple)]
    exact = sum(case["matches_benchmark"] for case in cases)
    record("M3", "Valid multi-failure prediction", "All Validation rows with several recorded failures", exact > 0,
           {"rows": len(cases), "exact": exact, "cases": [{k: c[k] for k in ("udi", "recorded", "predicted")} for c in cases]})

    overstrain = single["OSF"][0]
    plain = predict(overstrain)
    report = call.ok("/api/manufacturing/report", {"diagnosis": plain["id"]})["report"]
    page = call.ok(f"/reports/{report}")
    record("M4", "Prediction without an image", "The overstrain row of M2, no picture",
           plain["fusion"]["state"] == "TABULAR_ONLY" and "Aucune image fournie" in page,
           {"state": plain["fusion"]["state"], "report_created": True})

    pictures = held_out_pictures(platform)

    def attach(readings, picture, component="cutting_tool"):
        diagnosis = predict(readings)
        updated = call.ok("/api/manufacturing/catalog-image",
                          {"diagnosis": diagnosis["id"], "image_id": picture["id"], "component": component})
        unchanged = updated["prediction"] == diagnosis["prediction"]
        return updated, {"folder": picture["folder"], "visual_status": updated["visual"]["status"],
                         "visual_label": updated["visual"]["label"], "state": updated["fusion"]["state"],
                         "tabular_result_unchanged": unchanged, "combined_score": updated["fusion"]["combined_score"]}

    def picture_case(key, title, rule, readings, candidates, expected):
        if not candidates:
            record(key, title, rule, None, {"candidates": 0, "held_out_pictures": len(pictures)})
            return None
        updated, detail = attach(readings, candidates[0])
        record(key, title, rule, detail["state"] == expected and detail["tabular_result_unchanged"],
               {**detail, "candidates": len(candidates), "held_out_pictures": len(pictures)})
        return updated

    relevant = picture_case(
        "M5", "Prediction with a relevant original image", "Overstrain row with the first held-out picture the model labels "
        "Crack with high confidence, in SHA-256 order. The analyst declares the component",
        overstrain, [p for p in pictures if p["label"] == "Crack"], "TABULAR_WITH_VISUAL")
    picture_case("M6", "Prediction with an inconclusive image", "Overstrain row with the first held-out picture whose result is "
                 "Inconclusive, in SHA-256 order", overstrain, [p for p in pictures if p["status"] == "INCONCLUSIVE"],
                 "TABULAR_WITH_INCONCLUSIVE_VISUAL")
    picture_case("M7", "Potentially contradictory visual observation", "Row of M1 with the first held-out picture from the Crack "
                 "folder, in SHA-256 order", {f: normal["record"][f] for f in normal["record"]},
                 [p for p in pictures if p["folder"].startswith("Crack")], "POTENTIAL_CONTRADICTION")

    base = normal["record"]
    outside = predict(base | {"torque_Nm": 500.0})
    missing = predict(base | {"torque_Nm": None})
    invalid = call("/api/manufacturing/predict", {"record": base | {"air_temperature_K": 25.0}})
    record("M8", "Invalid or out-of-distribution input", "Row of M1 with one reading changed on purpose: 500 Nm, blank torque, 25 K",
           outside["prediction"]["status"] == "OUT_OF_DISTRIBUTION" and not outside["prediction"]["detected"]
           and missing["prediction"]["status"] == "INSUFFICIENT_INFORMATION" and invalid[0] == 400,
           {"out_of_range": outside["prediction"]["reasons"], "blank": missing["prediction"]["status"],
            "invalid": invalid[1]["error"]})
    rare = next(m for m in normal["prediction"]["modes"] if m["mode"] == "RNF")
    record("M9", "Rare or unsupported failure category", "RNF, on the row of M1", rare["status"] == "UNSUPPORTED" and rare["score"] is None,
           {"status": rare["status"], "reason": rare["limitation"]})

    final = relevant or plain
    report = call.ok("/api/manufacturing/report", {"diagnosis": final["id"]})["report"]
    page = call.ok(f"/reports/{report}")
    evidence = [e for item in final["recommendations"] for e in item["evidence"]]
    record("M10", "Document-grounded diagnostic report", "Report of M5, or of M4 when M5 is not observed",
           bool(evidence) and all(f", p. {e['page']}" in page for e in evidence),
           {"citations": [{"title": e["title"], "page": e["page"], "role": e["role"], "document_sha256": e["content_sha256"]}
                          for e in evidence]})
    udis, uncertain = [int(held["udi"][i]) for i in order], None
    for i in order:
        readings = {"product_type": str(held["type"][i]), **dict(zip(ai4i_data.FIELDS, held["values"][i].tolist(), strict=True))}
        if platform.modes.predict(readings)["status"] == "UNCERTAIN":
            uncertain = predict(readings)["prediction"]
            break
    record("M11", "Low-confidence prediction", "First Validation row in UDI order whose result is Uncertain",
           None if uncertain is None else not uncertain["detected"],
           {"rows_available": len(udis), "status": uncertain and uncertain["status"],
            "modes": modes(uncertain) if uncertain else None})

    def upload(picture):
        """Attach a picture as a user would, through the upload route."""
        output = io.BytesIO()
        picture.save(output, "PNG")
        diagnosis = predict(overstrain)
        result = call.ok(f"/api/manufacturing/image?diagnosis={diagnosis['id']}&component=cutting_tool",
                         raw=output.getvalue(), media="image/png")
        return result, {"visual_status": result["visual"]["status"], "message": result["visual"]["message"],
                        "anomaly_score": result["visual"]["anomaly_score"], "state": result["fusion"]["state"],
                        "tabular_result_unchanged": result["prediction"] == diagnosis["prediction"]}

    from PIL import Image, ImageFilter, ImageOps
    with ZipFile(platform.vision.archive) as archive, \
            Image.open(io.BytesIO(archive.read(platform.vision.catalog_ids[pictures[0]["id"]]))) as image:
        blurred = ImageOps.exif_transpose(image).convert("RGB").filter(ImageFilter.GaussianBlur(25))
    result, detail = upload(blurred)
    record("M12", "Poor-quality image", "First held-out picture in SHA-256 order, blurred on purpose. A software check, not evidence",
           detail["visual_status"] == "POOR_QUALITY" and detail["anomaly_score"] is None and detail["tabular_result_unchanged"], detail)
    result, detail = upload(chart(held["values"][:, 3]))
    record("M13", "Unrelated image", "A chart drawn by this script from the Validation torque values, not a photograph",
           detail["visual_status"] == "UNSUPPORTED_IMAGE" and detail["anomaly_score"] is None and detail["tabular_result_unchanged"], detail)

    questions = json.loads((registry.ROOT / "configs/manufacturing_rag_questions.json").read_text(encoding="utf-8"))
    question = questions["sets"]["fresh"]["unsupported"][0]
    answer = call.ok("/api/manufacturing/documents", {"question": question["question"]})
    record("M14", "Question the documents cannot answer", "First unsupported question of the fresh document set",
           answer["status"] == "INSUFFICIENT_EVIDENCE" and not answer["evidence"], {"question": question["question"], "status": answer["status"]})

    kept = platform.modes, platform.inspector, platform.documents
    platform.modes = platform.inspector = platform.documents = None
    try:
        refused = [call(path, body) for path, body in (
            ("/api/manufacturing/predict", {"record": base}), ("/api/manufacturing/documents", {"question": "wear"}),
            ("/api/manufacturing/catalog-image", {"diagnosis": normal["id"], "image_id": pictures[0]["id"], "component": "cutting_tool"}))]
    finally:
        platform.modes, platform.inspector, platform.documents = kept
    record("M15", "Models not installed", "The same server with the Manufacturing services removed",
           all(status == 503 and set(body) == {"error"} for status, body in refused), {"answers": refused})
    page = call.ok("/api/evaluations")
    record("M16", "Measured results shown in the application", "Evaluation route compared with the registered packages",
           page["ai4i"]["status"]["package_sha256"] == registry.entry("ai4i_modes")[1]
           and page["scania"]["c1_package_sha256"] == registry.entry("scania_c1")[1] and bool(page["vision"]) and bool(page["documents"]),
           {"sections": [name for name, value in page.items() if value]})

    summary = {}
    for item in pictures:
        summary.setdefault(item["folder"], {}).setdefault(item["status"], 0)
        summary[item["folder"]][item["status"]] += 1
    named = [p for p in pictures if p["label"] is not None]
    agreement = {
        "single_failure_rows": {"rows": len(single), "exact": len(hits), "missed": [m for m in single if m not in hits]},
        "multiple_failure_rows": {"rows": len(cases), "exact": exact},
        "pictures_with_a_named_defect": {"pictures": len(named), "of": len(pictures),
                                         "matches_folder": sum(p["folder"].startswith(p["label"]) for p in named)},
        "note": "AI4I labels are simulated and Kaggle folder names were not checked by an expert."}
    return {"held_out_pictures": len(pictures), "by_folder": summary, "labelled_with_high_confidence": len(named)}, agreement


def chart(values):
    """A histogram, to stand for a picture that shows no industrial part."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from PIL import Image

    figure = Figure(figsize=(6, 5), dpi=100)
    FigureCanvasAgg(figure)
    axes = figure.add_subplot()
    axes.hist(values, bins=30)
    axes.set_xlabel("Torque (Nm)")
    figure.canvas.draw()
    return Image.fromarray(np.asarray(figure.canvas.buffer_rgba())).convert("RGB")


def scania(call, platform, record, database, approver, operator):
    fleet = platform.fleet
    threshold = fleet.package["policy"]["threshold"]
    ends = np.array([stop - 1 for _, stop in fleet.rows.values()])
    vehicles = list(fleet.rows)
    flagged = [v for v, s in zip(vehicles, fleet._risk(ends), strict=True) if s >= threshold]
    first, second = flagged[:2]

    history = call.ok(f"/api/fleet/vehicle?id={first}")
    start, stop = fleet.rows[first]
    record("S1", "Original vehicle observation", "Lowest vehicle number whose last readout reaches the threshold. No outcome was read",
           history["steps"] == fleet.times[start:stop].tolist(),
           {"readouts": len(history["steps"]), "last_step": history["steps"][-1], "vehicles_reaching_threshold": len(flagged),
            "fleet": len(vehicles)})

    middle = len(history["steps"]) // 2
    before = fleet.evaluate(first, history["steps"][middle])
    original = fleet.x
    altered = np.array(original[:stop])
    altered[start + middle + 1:stop] = -1
    fleet.x = altered
    try:
        after = fleet.evaluate(first, history["steps"][middle])
    finally:
        fleet.x = original
    record("S2", "Valid temporal feature computation", "Middle readout of S1, scored before and after overwriting every later readout",
           before == after, {"step": history["steps"][middle], "result_changed": before != after})

    result = call.ok("/api/fleet/evaluate", {"vehicle": first, "step": history["steps"][-1]})
    risk = result["risk"]
    record("S3", "Authenticated C1 inference", "Last readout of S1",
           np.isclose(risk["score"], history["risk_scores"][-1], rtol=0, atol=1e-12)
           and result["provenance"]["c1_package_sha256"] == registry.entry("scania_c1")[1],
           {"score": risk["score"], "semantics": risk["semantics"], "package_sha256": result["provenance"]["c1_package_sha256"]})
    horizons = result["survival"]["horizons"]
    rising = all(a[m] <= b[m] for m in ("cox_ph", "weibull_aft") for a, b in zip(horizons, horizons[1:]))
    record("S4", "Survival inference", "Same step", rising, {"horizons": horizons, "calibrated": False})
    left = result["remaining_time"]
    record("S5", "Remaining-time inference", "Same step", left["q10"] < left["median"] < left["q90"],
           {k: left[k] for k in ("q10", "median", "q90", "unit", "target", "beyond_observed_follow_up", "calibrated")})
    record("S6", "Risk evaluation", "Same step", risk["level"] == "REVIEW",
           {"level": risk["level"], "threshold": risk["threshold"], "policy": risk["policy"],
            "approval": risk["policy_approval"], "held_out_evaluation": risk["policy_evaluation"]})
    proposal = result["recorded_proposal"]
    quiet = next(v for v in vehicles if v not in flagged)
    routine = call.ok("/api/fleet/evaluate", {"vehicle": quiet, "step": fleet.vehicles(str(quiet))["vehicles"][0]["last_step"]})
    record("S7", "Maintenance proposal when justified", "S1, compared with the lowest vehicle number below the threshold",
           proposal["status"] == "PENDING" and routine["recorded_proposal"] is None,
           {"above_threshold": proposal["status"], "below_threshold": None})

    decision = {"proposal": proposal["id"], "version": proposal["version"], "decision": "APPROVED", "reason": "Acceptance run"}
    anonymous = call("/api/decisions/decide", decision)[0]
    call.ok("/api/login", {"username": "operator", "password": operator})
    unprivileged = call("/api/decisions/decide", decision)[0]
    call.ok("/api/login", {"username": "approver", "password": approver})
    approved = call.ok("/api/decisions/decide", decision)
    record("S8", "Human approval", "The proposal of S7, tried without sign-in, as operator, then as approver",
           (anonymous, unprivileged) == (403, 403) and approved["decision"] == "APPROVED",
           {"anonymous": anonymous, "operator": unprivileged, "approver": 200,
            "note": "The script signs in with a temporary approver account to exercise the flow."})
    order = approved["work_order_id"]
    moved = call.ok("/api/work-orders/advance", {"work_order": order, "status": "IN_PROGRESS"})
    record("S9", "Work order creation", "Created by S8", bool(order) and moved["status"] == "IN_PROGRESS", {"created": "OPEN", "then": moved["status"]})
    again, message = call("/api/decisions/decide", decision)
    repeated = call.ok("/api/fleet/evaluate", {"vehicle": first, "step": history["steps"][-1]})
    record("S10", "Duplicate approval prevention", "S8 sent again, and S3 evaluated again",
           again == 409 and repeated["recorded_proposal"]["id"] == proposal["id"]
           and platform.store.monitoring()["work_orders"] == {"IN_PROGRESS": 1},
           {"second_approval": again, "message": message["error"], "work_orders": platform.store.monitoring()["work_orders"]})

    steps = call.ok(f"/api/fleet/vehicle?id={second}")["steps"]
    pending = call.ok("/api/fleet/evaluate", {"vehicle": second, "step": steps[-1]})["recorded_proposal"]
    rejected = call.ok("/api/decisions/decide", {"proposal": pending["id"], "version": pending["version"],
                                                 "decision": "REJECTED", "reason": "Acceptance run"})
    listed = call.ok("/api/decisions")["proposals"]
    call.server.shutdown()
    call.server.server_close()
    platform.store = Store(database)
    call.server = serve(platform)
    reread = call.ok("/api/decisions")["proposals"]
    audit = call.ok("/api/platform")["audit"]
    record("S11", "Database persistence", "Restart the server on the same file", reread == listed and audit["chain_intact"],
           {"proposals": len(reread), "rejected_opened_work_order": rejected["work_order_id"] is not None,
            "audit_events": audit["events"], "chain_intact": audit["chain_intact"]})
    prefix = str(first)[:2]
    matched, none = (call.ok(f"/api/fleet/vehicles?q={q}") for q in (prefix, "000"))
    record("S13", "Vehicle search", "First two digits of the vehicle of S1, then a prefix no vehicle has",
           bool(matched["vehicles"]) and all(str(v["vehicle"]).startswith(prefix) for v in matched["vehicles"])
           and none["total"] == 0, {"matching": matched["total"], "unknown_prefix": none["total"]})
    curve = result["survival"]["curve"]
    same = all(np.isclose(1 - curve[m][curve["steps"].index(h["horizon"])], h[m], rtol=0, atol=1e-9)
               for h in horizons for m in ("cox_ph", "weibull_aft"))
    falling = all(a >= b for m in ("cox_ph", "weibull_aft") for a, b in zip(curve[m], curve[m][1:]))
    record("S14", "Survival curves", "Same step as S3, compared with the horizon table of S4", same and falling,
           {"steps": [curve["steps"][0], curve["steps"][-1]], "never_rises": falling, "agrees_with_horizons": same})
    after = call("/api/decisions/decide", {"proposal": pending["id"], "version": pending["version"],
                                           "decision": "APPROVED", "reason": "Acceptance run"})[0]
    record("S15", "Human rejection", "Proposal of the second flagged vehicle, refused, then approved again on purpose",
           rejected["decision"] == "REJECTED" and rejected["work_order_id"] is None and after == 409,
           {"decision": rejected["decision"], "work_order": rejected["work_order_id"], "approval_after_rejection": after})
    report = call.ok("/api/fleet/report", {"evaluation": result["id"]})["report"]
    page = call.ok(f"/reports/{report}")
    stored = platform.store.prediction(result["id"], "SCANIA")
    record("S12", "Frontend and backend consistency", "S3 in the API response, the database and the report page",
           stored["risk"] == risk and shown(risk["score"], ".4f") in page and f"{left['median']:.0f} " in page
           and all(shown(h["cox_ph"], ".2%") in page for h in horizons),
           {"api_equals_database": stored["risk"] == risk, "report_shows_same_values": True,
            "browser": "Checked separately, see the acceptance document."})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vision-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    scenarios = []

    def record(key, title, selection, passed, detail):
        status = "NOT_OBSERVED" if passed is None else "PASSED" if passed else "FAILED"
        scenarios.append({"id": key, "scenario": title, "selection": selection, "status": status, "result": detail})
        print(f"{key:4} {status:13} {title}", flush=True)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        database = Path(folder) / "acceptance.sqlite3"
        platform = load_platform(Vision(args.vision_archive), database)
        passwords = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
        platform.store.add_user("approver", passwords[0], "approver")
        platform.store.add_user("operator", passwords[1], "operator")
        call = Client(serve(platform))
        pictures, agreement = manufacturing(call, platform, record)
        scania(call, platform, record, database, *passwords)
        call.server.shutdown()
        call.server.server_close()
    evidence = {"schema": "platform-acceptance-v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "command": "python -m scripts.run_acceptance --vision-archive archive.zip",
                "models": {name: row["sha256"] for name, row in registry.models().items()},
                "data": "Real AI4I Validation rows, held-out Kaggle pictures and held-out SCANIA training vehicles. "
                        "No protected Test file was opened.",
                "agreement_with_labels": agreement, "pictures": pictures, "scenarios": scenarios}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, indent=1) + "\n", encoding="utf-8", newline="\n")
    counts = {status: sum(s["status"] == status for s in scenarios) for status in ("PASSED", "FAILED", "NOT_OBSERVED")}
    print(json.dumps({"counts": counts, "agreement": agreement, "pictures": pictures}))
    raise SystemExit(bool(counts["FAILED"]))


if __name__ == "__main__":
    main()
