from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class InvariantViolation:
    rule_name: str
    target_path: str
    message: str
    severity: str


class ASTHealthGate:
    def __init__(self, max_complexity_limit: int = 15) -> None:
        self.max_complexity_limit = max_complexity_limit

    def calculate_complexity(self, node: ast.AST) -> int:
        complexity = 1
        for child in ast.walk(node):
            if isinstance(
                child,
                (
                    ast.If,
                    ast.While,
                    ast.For,
                    ast.AsyncFor,
                    ast.ExceptHandler,
                    ast.With,
                    ast.AsyncWith,
                    ast.Assert,
                ),
            ):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1
        return complexity

    def _is_type_annotated(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
        if node.returns is None:
            return False
        args = node.args
        all_args = args.posonlyargs + args.args + args.kwonlyargs
        return all(
            a.annotation is not None for a in all_args if a.arg not in ("self", "cls")
        )

    def check_file(self, file_path: Path) -> list[InvariantViolation]:
        violations: list[InvariantViolation] = []
        try:
            content = file_path.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(file_path))
        except (OSError, SyntaxError) as err:
            violations.append(
                InvariantViolation(
                    rule_name="SYNTAX_VALIDITY",
                    target_path=str(file_path),
                    message=f"Failed to parse source file: {err}",
                    severity="CRITICAL",
                )
            )
            return violations

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                c = self.calculate_complexity(node)
                if c > self.max_complexity_limit:
                    violations.append(
                        InvariantViolation(
                            rule_name="CYCLOMATIC_COMPLEXITY_BOUND",
                            target_path=str(file_path),
                            message=f"Function '{node.name}' complexity {c} exceeds limit {self.max_complexity_limit}",
                            severity="HIGH",
                        )
                    )
                if not self._is_type_annotated(node):
                    violations.append(
                        InvariantViolation(
                            rule_name="TYPE_ANNOTATION_SOUNDNESS",
                            target_path=str(file_path),
                            message=f"Function '{node.name}' lacks return or parameter type annotations",
                            severity="MEDIUM",
                        )
                    )

            elif isinstance(node, ast.ExceptHandler):
                if node.type is None or (
                    isinstance(node.type, ast.Name) and node.type.id == "BaseException"
                ):
                    violations.append(
                        InvariantViolation(
                            rule_name="EXCEPTION_SPECIFICITY",
                            target_path=str(file_path),
                            message="Bare except or BaseException catch-all is prohibited",
                            severity="HIGH",
                        )
                    )

            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in ("eval", "exec", "breakpoint")
            ):
                violations.append(
                    InvariantViolation(
                        rule_name="PROHIBITED_PRIMITIVES",
                        target_path=str(file_path),
                        message=f"Invocation of prohibited primitive '{node.func.id}'",
                        severity="CRITICAL",
                    )
                )

        return violations
