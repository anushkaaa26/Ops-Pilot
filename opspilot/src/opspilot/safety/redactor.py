from typing import Dict, Tuple
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig


class BankingPIIRedactor:
    """Redacts standard PII and banking-specific identifiers before LLM or log ingestion."""

    def __init__(self) -> None:
        self.analyzer = AnalyzerEngine()
        self.anonymizer = AnonymizerEngine()
        self._register_banking_recognizers()

    def _register_banking_recognizers(self) -> None:
        pan_pattern = Pattern(name="indian_pan_pattern", regex=r"\b[A-Z]{5}[0-9]{4}[A-Z]{1}\b", score=0.85)
        pan_recognizer = PatternRecognizer(
            supported_entity="IN_PAN", patterns=[pan_pattern], context=["pan", "tax", "kyc", "account"]
        )

        in_gov_id_pattern = Pattern(
            name="in_gov_id_pattern",
            regex=r"\b[2-9]{1}[0-9]{3}[\s-]?[0-9]{4}[\s-]?[0-9]{4}\b",
            score=0.85,
        )
        in_gov_id_recognizer = PatternRecognizer(
            supported_entity="IN_GOV_ID",
            patterns=[in_gov_id_pattern],
            context=["uid", "kyc", "aadhaar", "aadhar", "verification"],
        )

        iban_pattern = Pattern(name="iban_pattern", regex=r"\b[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}\b", score=0.85)
        iban_recognizer = PatternRecognizer(
            supported_entity="BANK_IBAN", patterns=[iban_pattern], context=["iban", "swift", "sepa", "wire"]
        )

        self.analyzer.registry.add_recognizer(pan_recognizer)
        self.analyzer.registry.add_recognizer(in_gov_id_recognizer)
        self.analyzer.registry.add_recognizer(iban_recognizer)

    def redact(self, text: str) -> Tuple[str, Dict[str, int]]:
        results = self.analyzer.analyze(
            text=text,
            language="en",
            entities=["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "CREDIT_CARD", "IN_PAN", "IN_GOV_ID", "BANK_IBAN"],
        )
        counts: Dict[str, int] = {}
        for res in results:
            counts[res.entity_type] = counts.get(res.entity_type, 0) + 1

        operators = {
            "DEFAULT": OperatorConfig("replace", {"new_value": "[PII_REDACTED]"}),
            "IN_PAN": OperatorConfig("replace", {"new_value": "[PAN_REDACTED]"}),
            "IN_GOV_ID": OperatorConfig("replace", {"new_value": "[Aadhaar Redacted]"}),
            "BANK_IBAN": OperatorConfig("replace", {"new_value": "[IBAN_REDACTED]"}),
            "EMAIL_ADDRESS": OperatorConfig("replace", {"new_value": "[EMAIL_REDACTED]"}),
        }
        anonymized = self.anonymizer.anonymize(text=text, analyzer_results=results, operators=operators)
        return anonymized.text, counts
