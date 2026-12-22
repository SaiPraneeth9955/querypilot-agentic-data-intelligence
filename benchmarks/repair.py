"""Exercise genuine model repair with an explicitly injected first SQL candidate."""
import argparse
import json
from pathlib import Path

from querypilot import data, sql
from querypilot.agent import MODELS, Candidate, Intent, Ollama, investigate
from querypilot.evaluation import equivalent

SCENARIOS = (
    ("commerce", "Count paid orders.", "SELECT count(*) FROM orders WHERE payment_status = 'paid'",
     "SELECT count(*) FROM orders WHERE status = 'paid'"),
    ("subscriptions", "Return the sum of collected revenue.", "SELECT sum(amount) FROM invoice_archive WHERE paid_on IS NOT NULL",
     "SELECT sum(amount) FROM invoices WHERE paid_on IS NOT NULL"),
    ("operations", "Count late deliveries by warehouse name.",
     "SELECT w.name, count(*) FROM shipments s JOIN warehouses w ON w.id=s.warehouse_ref WHERE delivered_on > promised_on GROUP BY 1",
     "SELECT w.name,count(*) FROM shipments s JOIN warehouses w ON w.id=s.warehouse_id WHERE delivered_on > promised_on GROUP BY 1"),
)


class InjectedFirstCandidate:
    name = "ollama-after-injected-fault"

    def __init__(self, provider: Ollama, faulty: str):
        self.provider = provider
        self.faulty = faulty
        self.repair_version = provider.repair_version

    def embed(self, meta, question):
        return self.provider.embed(meta, question)

    def generate(self, model, payload):
        if "error" in payload:
            return self.provider.generate(model, payload)
        return Candidate(decision="query", intent=Intent(measure="", dimensions="", filters="", period="",
                         ordering=""), sql=self.faulty, assumptions="", message="Injected diagnostic fault"), {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data.initialize()
    provider = Ollama(dedicated_repair=not args.legacy)
    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        for model in MODELS:
            for dataset, question, faulty, reference in SCENARIOS:
                evidence = investigate(dataset, question, model, "agent", InjectedFirstCandidate(provider, faulty))
                expected = sql.run(dataset, reference)
                correct = evidence["status"] == "complete" and equivalent(
                    evidence["result"], expected, False, flexible_columns=dataset == "operations")
                stream.write(json.dumps({"dataset": dataset, "model": model, "correct": correct,
                                         "reference_sql": reference, "expected": expected, "evidence": evidence}) + "\n")
                stream.flush()
                print(model, dataset, evidence["status"], correct, len(evidence["attempts"]), flush=True)
            provider.unload(model)


if __name__ == "__main__":
    main()
