from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.policy import (
    Policy,
    PolicyCreateRequest,
    PolicyEvaluationRequest,
    PolicyEvaluationResult,
)
from app.services.policy_engine import PolicyEvaluationEngine
from app.services.policy_store import (
    InMemoryPolicyStore,
    PolicyAlreadyExistsError,
    get_policy_store,
)

router = APIRouter()


def get_policy_engine(
    store: Annotated[InMemoryPolicyStore, Depends(get_policy_store)],
) -> PolicyEvaluationEngine:
    return PolicyEvaluationEngine(store)


@router.get(
    "",
    response_model=list[Policy],
    summary="List configured policies",
)
def list_policies(
    store: Annotated[InMemoryPolicyStore, Depends(get_policy_store)],
) -> list[Policy]:
    return store.list_policies()


@router.get(
    "/{policy_id}",
    response_model=Policy,
    responses={404: {"description": "Policy not found"}},
    summary="Get a policy by ID",
)
def get_policy(
    policy_id: str,
    store: Annotated[InMemoryPolicyStore, Depends(get_policy_store)],
) -> Policy:
    policy = store.get_policy(policy_id)
    if policy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Policy '{policy_id}' not found.",
        )
    return policy


@router.post(
    "",
    response_model=Policy,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Policy ID already exists"}},
    summary="Create a policy",
)
def create_policy(
    request: PolicyCreateRequest,
    store: Annotated[InMemoryPolicyStore, Depends(get_policy_store)],
) -> Policy:
    try:
        return store.create_policy(request)
    except PolicyAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/evaluate",
    response_model=PolicyEvaluationResult,
    summary="Evaluate policies against an event",
    description=(
        "Evaluates enabled, applicable business policies deterministically against "
        "an event and optional validated intelligence analysis. Resulting actions "
        "are never executed automatically."
    ),
)
def evaluate_policies(
    request: PolicyEvaluationRequest,
    engine: Annotated[PolicyEvaluationEngine, Depends(get_policy_engine)],
) -> PolicyEvaluationResult:
    return engine.evaluate(request)
