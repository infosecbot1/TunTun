"""Offline actual-generator diagnostic; strong refs forbid GC-based completion."""
import asyncio
import json
import runpy


async def main():
    helpers = runpy.run_path("tests/integration/providers/test_output_pipeline.py")
    pipeline, _, response, route, context, budget, attempts = (
        helpers["output_pipeline_case"].__wrapped__()
    )
    inner_streams = []
    source_streams = []
    original_runner_stream = pipeline._attempt_runner.stream
    original_tts_stream = pipeline._tts.synthesize

    def record_runner(*args, **kwargs):
        stream = original_runner_stream(*args, **kwargs)
        inner_streams.append(stream)
        return stream

    def record_source(*args, **kwargs):
        stream = original_tts_stream(*args, **kwargs)
        source_streams.append(stream)
        return stream

    # Capture only: both returned iterators run their original implementations.
    pipeline._attempt_runner.stream = record_runner
    pipeline._tts.synthesize = record_source
    outer = None
    try:
        validated = await pipeline.validate(response, route)
        outer = pipeline.synthesize(validated, context)
        first = await anext(outer)
        assert not first.final and first.pcm
        assert len(inner_streams) == len(source_streams) == 1
        await outer.aclose()
        state = {
            "outer_closed": outer.ag_frame is None,
            "inner_closed": inner_streams[0].ag_frame is None,
            "source_closed": source_streams[0].ag_frame is None,
            "reservations": len(budget.reservation_ids),
            "terminal_budget_pairs": len(budget.terminal_pairs),
            "completed_attempts": len(attempts.completed),
        }
        print("after_outer_aclose=" + json.dumps(state, sort_keys=True))
        assert state == {
            "outer_closed": True,
            "inner_closed": False,
            "source_closed": False,
            "reservations": 1,
            "terminal_budget_pairs": 0,
            "completed_attempts": 0,
        }
    finally:
        if outer is not None:
            await outer.aclose()
        try:
            for stream in inner_streams:
                await stream.aclose()
        finally:
            for stream in source_streams:
                await stream.aclose()
        pipeline._attempt_runner.stream = original_runner_stream
        pipeline._tts.synthesize = original_tts_stream
    assert all(stream.ag_frame is None for stream in inner_streams + source_streams)
    assert len(budget.terminal_pairs) == len(attempts.completed) == 1
    assert attempts.all_completions_after_budget_commit(budget)
    pending = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    assert not pending
    print("explicit_cleanup=all_iterators_closed budget_terminal=1 completed_attempts=1 pending_tasks=0")


asyncio.run(main())
