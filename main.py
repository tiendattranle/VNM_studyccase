import json
import argparse
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


# ============================================================
# OPERATOR
# ============================================================

class Operator(ABC):

    @abstractmethod
    def evaluate(self, actual: Any, expected: Any) -> bool:
        pass

    @abstractmethod
    def get_error_message(
        self,
        field: str,
        actual: Any,
        expected: Any
    ) -> str:
        pass


class EqualOperator(Operator):

    def evaluate(self, actual, expected) -> bool:
        return actual == expected

    def get_error_message(self, field, actual, expected) -> str:
        return (
            f"{field} must equal {expected}, "
            f"got {actual}"
        )


class GreaterThanOperator(Operator):

    def evaluate(self, actual, expected) -> bool:
        return actual > expected

    def get_error_message(self, field, actual, expected) -> str:
        return (
            f"{field} must be greater than {expected}, "
            f"got {actual}"
        )


class LessThanOperator(Operator):

    def evaluate(self, actual, expected) -> bool:
        return actual < expected

    def get_error_message(self, field, actual, expected) -> str:
        return (
            f"{field} must be less than {expected}, "
            f"got {actual}"
        )


class InOperator(Operator):

    def evaluate(self, actual, expected) -> bool:
        return actual in expected

    def get_error_message(self, field, actual, expected) -> str:
        return (
            f"{field} must be in {expected}, "
            f"got {actual}"
        )


class NotNullOperator(Operator):

    def evaluate(self, actual, expected=None) -> bool:
        return actual is not None

    def get_error_message(self, field, actual, expected) -> str:
        return f"{field} must not be null"


# ============================================================
# OPERATOR FACTORY
# ============================================================

class OperatorFactory:

    _operators = {
        "EQ": EqualOperator,
        "GT": GreaterThanOperator,
        "LT": LessThanOperator,
        "IN": InOperator,
        "NOT_NULL": NotNullOperator
    }

    @classmethod
    def create(cls, operator_name: str) -> Operator:

        operator_class = cls._operators.get(operator_name)

        if operator_class is None:
            raise ValueError(
                f"Unsupported operator: {operator_name}"
            )

        return operator_class()


# ============================================================
# SEVERITY
# ============================================================

class Severity(ABC):

    @abstractmethod
    def is_blocking(self) -> bool:
        pass


class ErrorSeverity(Severity):

    def is_blocking(self) -> bool:
        return True


class WarningSeverity(Severity):

    def is_blocking(self) -> bool:
        return False


# ============================================================
# SEVERITY FACTORY
# ============================================================

class SeverityFactory:

    _severities = {
        "ERROR": ErrorSeverity,
        "WARNING": WarningSeverity
    }

    @classmethod
    def create(cls, severity_name: str) -> Severity:

        severity_class = cls._severities.get(severity_name)

        if severity_class is None:
            raise ValueError(
                f"Unsupported severity: {severity_name}"
            )

        return severity_class()


# ============================================================
# RULE
# ============================================================

@dataclass
class Rule:
    rule_id: str
    field: str
    operator: Operator
    value: Any
    severity: Severity


# ============================================================
# RULE RESULT
# ============================================================

@dataclass
class RuleResult:
    rule_id: str
    passed: bool
    message: str | None = None


# ============================================================
# EVALUATION RESULT
# ============================================================

@dataclass
class EvaluationResult:
    passed: bool
    results: list[RuleResult]


# ============================================================
# RULE ENGINE
# ============================================================

class RuleEngine:

    def evaluate(
        self,
        data: dict[str, Any],
        rules: list[Rule]
    ) -> EvaluationResult:

        results = []

        # True nếu có ít nhất một blocking rule fail
        has_blocking_failure = False

        for rule in rules:

            passed, message = self._evaluate_rule(
                data,
                rule
            )

            # Lưu kết quả của rule
            results.append(
                RuleResult(
                    rule_id=rule.rule_id,
                    passed=passed,
                    message=message
                )
            )

            # ERROR -> blocking
            # WARNING -> non-blocking
            if (
                not passed
                and rule.severity.is_blocking()
            ):
                has_blocking_failure = True

        return EvaluationResult(
            passed=not has_blocking_failure,
            results=results
        )

    def _evaluate_rule(
        self,
        data: dict[str, Any],
        rule: Rule
    ) -> tuple[bool, str | None]:

        # ----------------------------------------------------
        # NOT_NULL
        # ----------------------------------------------------

        if isinstance(rule.operator, NotNullOperator):

            # Field không tồn tại cũng được xem là null
            if rule.field not in data:
                return (
                    False,
                    rule.operator.get_error_message(
                        rule.field,
                        None,
                        None
                    )
                )

            actual = data[rule.field]

            passed = rule.operator.evaluate(
                actual,
                None
            )

            if passed:
                return True, None

            return (
                False,
                rule.operator.get_error_message(
                    rule.field,
                    actual,
                    None
                )
            )

        # ----------------------------------------------------
        # Các operator khác
        # ----------------------------------------------------

        # Field không tồn tại
        if rule.field not in data:

            return (
                False,
                f"Field '{rule.field}' does not exist"
            )

        actual = data[rule.field]

        try:

            passed = rule.operator.evaluate(
                actual,
                rule.value
            )

        except (TypeError, ValueError):

            return (
                False,
                f"Invalid value for field '{rule.field}'"
            )

        if passed:
            return True, None

        return (
            False,
            rule.operator.get_error_message(
                rule.field,
                actual,
                rule.value
            )
        )


# ============================================================
# JSON -> RULE OBJECTS
# ============================================================

def parse_rules(
    rule_data: list[dict[str, Any]]
) -> list[Rule]:

    rules = []

    for item in rule_data:

        # "GT" -> GreaterThanOperator()
        operator = OperatorFactory.create(
            item["operator"]
        )

        # "ERROR" -> ErrorSeverity()
        severity = SeverityFactory.create(
            item["severity"]
        )

        rule = Rule(
            rule_id=item["ruleId"],
            field=item["field"],
            operator=operator,
            value=item.get("value"),
            severity=severity
        )

        rules.append(rule)

    return rules


# ============================================================
# LOAD JSON FILE
# ============================================================

def load_json_file(
    file_path: str
) -> Any:

    try:

        with open(
            file_path,
            "r",
            encoding="utf-8"
        ) as file:

            return json.load(file)

    except FileNotFoundError:

        raise ValueError(
            f"File not found: {file_path}"
        )

    except json.JSONDecodeError as e:

        raise ValueError(
            f"Invalid JSON in {file_path}: {e}"
        )


# ============================================================
# RESULT -> JSON
# ============================================================

def result_to_dict(
    result: EvaluationResult
) -> dict[str, Any]:

    return {
        "passed": result.passed,

        "results": [
            {
                "ruleId": rule_result.rule_id,
                "passed": rule_result.passed,
                **(
                    {
                        "message": rule_result.message
                    }
                    if rule_result.message is not None
                    else {}
                )
            }

            for rule_result in result.results
        ]
    }


# ============================================================
# MAIN
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description="Rule Engine"
    )

    parser.add_argument(
        "data_file",
        help="Path to data JSON file"
    )

    parser.add_argument(
        "rules_file",
        help="Path to rules JSON file"
    )

    args = parser.parse_args()

    try:
        data = load_json_file(args.data_file)
        rule_data = load_json_file(args.rules_file)

        rules = parse_rules(rule_data)

    except (ValueError, KeyError) as e:
        print(f"Error: {e}")
        return
    
    engine = RuleEngine()

    result = engine.evaluate(
        data,
        rules
    )

    print(
        json.dumps(
            result_to_dict(result),
            indent=2,
            ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()
