from app.procurement.developer_ecc import (
    ECC_LICENSE,
    ECC_SOURCE_REF,
    ENGINEERING_PHASES,
    METHODOLOGY_ID,
    attach_engineering_workflow,
    build_ecc_context,
)


def test_ecc_context_is_compact_and_company_metadata_only():
    context = build_ecc_context("ar", ["HR", "Projects"], "company_admin")
    assert context["methodology"] == METHODOLOGY_ID
    assert context["license"] == ECC_LICENSE
    assert context["source_ref"] == ECC_SOURCE_REF
    assert context["existing_company_module_names"] == ["HR", "Projects"]
    assert "company_id" in " ".join(context["security_guardrails"])
    assert all("record" not in name.lower() for name in context["existing_company_module_names"])


def test_ecc_context_limits_module_names_and_normalizes_language():
    names = [f"module-{index}" for index in range(150)]
    context = build_ecc_context("xx", names, "employee")
    assert context["language"] == "en"
    assert len(context["existing_company_module_names"]) == 100


def test_workflow_is_pending_and_never_claims_execution():
    result = attach_engineering_workflow({"summary": "Plan", "production_changed": False})
    method = result["engineering_methodology"]
    assert method["status"] == "planning_guidance_only"
    assert method["execution_capability"] == "not_enabled"
    assert all(step["status"] == "pending" for step in method["workflow"])
    assert len(method["workflow"]) == len(ENGINEERING_PHASES)


def test_workflow_does_not_mutate_original_plan():
    original = {"summary": "Plan"}
    result = attach_engineering_workflow(original)
    assert "engineering_methodology" not in original
    assert "engineering_methodology" in result


def test_security_guardrails_prohibit_generated_code_execution():
    context = build_ecc_context("en", [], "company_admin")
    guardrails = " ".join(context["security_guardrails"]).lower()
    assert "do not execute model-generated" in guardrails
    assert "other companies" in guardrails
