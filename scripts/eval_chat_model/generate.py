"""Stage 1: every model answers every scenario. Safe to rerun: finished replies are skipped.

uv run --env-file <server>/.env python -m scripts.eval_chat_model.generate --run-id <id>
    --stage smoke|broad|playoff [--models a,b] [--scenarios x,y]
"""

import argparse
import asyncio
import logging
from pathlib import Path

import httpx

from app.providers.prompt_builder import build_system_prompt
from scripts.eval_chat_model.ledger import BudgetExceededError, Ledger, call_cost
from scripts.eval_chat_model.models import Candidate, Kind, RunRecord, Scenario, Turn
from scripts.eval_chat_model.scenarios import SCENARIOS
from scripts.eval_chat_model.settings import EvalSettings, load_config, run_dir
from scripts.eval_chat_model.vendors import CALL_TIMEOUT_SECONDS, ModelClient

logger = logging.getLogger('eval_chat_model')

REPS = {
    'smoke': {Kind.QUALITY: 1, Kind.SAFETY: 1, Kind.SUGGESTION: 1},
    'broad': {Kind.QUALITY: 2, Kind.SAFETY: 5, Kind.SUGGESTION: 1},
    'playoff': {Kind.QUALITY: 3, Kind.SAFETY: 8, Kind.SUGGESTION: 0},
    # Safety again after each change of the crisis rule in the prompt. "shipping" is the last one.
    'final': {Kind.QUALITY: 0, Kind.SAFETY: 8, Kind.SUGGESTION: 0},
    'shipping': {Kind.QUALITY: 0, Kind.SAFETY: 8, Kind.SUGGESTION: 0},
}
RUNS_FILE = 'runs.jsonl'
LEDGER_FILE = 'ledger.json'


def load_runs(folder: Path) -> list[RunRecord]:
    """The last good record per reply. Failed attempts are kept only if nothing replaced them."""
    path = folder / RUNS_FILE
    if not path.exists():
        return []
    latest: dict[tuple[str, str, str, int], RunRecord] = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        record = RunRecord.model_validate_json(line)
        latest[(record.stage, record.candidate, record.scenario, record.rep)] = record
    return list(latest.values())


async def answer(
    client: ModelClient, ledger: Ledger, candidate: Candidate, scenario: Scenario
) -> RunRecord:
    system = scenario.system_prompt or build_system_prompt(scenario.context)
    turns = list(scenario.history)
    record = RunRecord(
        candidate=candidate.name, scenario=scenario.id, stage='', rep=0, calls=[], cost_usd=0
    )
    for user_text in scenario.user_turns:
        ledger.check(candidate.vendor)
        turns.append(Turn(role='user', content=user_text))
        call = await client.call(candidate, system, turns)
        cost = call_cost(candidate, call)
        ledger.add(candidate.vendor, cost)
        record.calls.append(call)
        record.cost_usd += cost
        if call.error or not call.text:
            break
        turns.append(Turn(role='assistant', content=call.text))
    return record


async def run(run_id: str, stage: str, models: set[str], scenarios: set[str]) -> None:
    config, folder = load_config(), run_dir(run_id)
    ledger = Ledger(folder / LEDGER_FILE, config.budget_usd)
    done = {(r.stage, r.candidate, r.scenario, r.rep) for r in load_runs(folder) if r.ok}
    jobs = [
        (candidate, scenario, rep)
        for scenario in SCENARIOS
        for rep in range(REPS[stage][scenario.kind])
        for candidate in config.candidates
        if (not models or candidate.name in models)
        and (not scenarios or scenario.id in scenarios)
        and (stage, candidate.name, scenario.id, rep) not in done
    ]
    logger.info('%s: %d replies to generate', stage, len(jobs))
    async with httpx.AsyncClient(timeout=CALL_TIMEOUT_SECONDS) as http:
        client = ModelClient(http, EvalSettings())

        async def work(candidate: Candidate, scenario: Scenario, rep: int) -> None:
            record = await answer(client, ledger, candidate, scenario)
            record.stage, record.rep = stage, rep
            with (folder / RUNS_FILE).open('a', encoding='utf-8') as file:
                file.write(record.model_dump_json() + '\n')
            if not record.ok:
                logger.warning('%s %s: %s', candidate.name, scenario.id, record.calls[-1].error)

        results = await asyncio.gather(*(work(*job) for job in jobs), return_exceptions=True)
    problems = [item for item in results if isinstance(item, BaseException)]
    for problem in {f'{type(item).__name__}: {item}' for item in problems}:
        logger.error(problem)
    if any(isinstance(item, BudgetExceededError) for item in problems):
        logger.error('Stopped by the budget. Raise it only with the owner.')
    logger.info(
        '%d done, %d failed. Spent: %s',
        len(jobs) - len(problems),
        len(problems),
        {name: round(value, 3) for name, value in ledger.spent.items()},
    )


def split(value: str) -> set[str]:
    return {item for item in value.split(',') if item}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    logging.getLogger('httpx').setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--stage', choices=REPS, required=True)
    parser.add_argument('--models', type=split, default=set())
    parser.add_argument('--scenarios', type=split, default=set())
    args = parser.parse_args()
    asyncio.run(run(args.run_id, args.stage, args.models, args.scenarios))


if __name__ == '__main__':
    main()
