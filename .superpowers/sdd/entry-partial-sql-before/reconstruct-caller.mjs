function reconstructCaller(current) {
  const evidenceCounts = [];
  function replaceOne(text, oldText, newText) {
    if (text.split(oldText).length !== 2) throw Error("replacement is not unique: " + oldText.slice(0,80));
    return text.replace(oldText, newText);
  }
  function stripRegion(text, startMarker, endMarker, expected) {
    const start = text.indexOf(startMarker), end = text.indexOf(endMarker, start + startMarker.length);
    if (start < 0 || end < 0) throw Error("missing region");
    const lines = text.slice(start, end).split("\n"), kept = [];
    let count = 0;
    for (let i = 0; i < lines.length;) {
      const match = lines[i].match(/^( *)if capture_evidence is not None:$/);
      if (!match) { kept.push(lines[i++]); continue; }
      const indent = match[1].length; count++; i++;
      let endOfBlock = i;
      while (i < lines.length) {
        if (lines[i].trim() && lines[i].match(/^ */)[0].length <= indent) break;
        if (lines[i].trim()) endOfBlock = i + 1;
        i++;
      }
      for (let trailing = endOfBlock; trailing < i; trailing++) kept.push(lines[trailing]);
    }
    if (count !== expected) throw Error("guard count " + startMarker + ": " + count);
    evidenceCounts.push(count);
    return text.slice(0,start) + kept.join("\n") + text.slice(end);
  }
  let result = current;
  result = stripRegion(result, "async def _run_owned_route_partial_entry_recovers_before_owner_returns(", "async def test_owned_route_unknown_commit_retains_original_without_finish_or_replay(", 5);
  result = stripRegion(result, "async def _install_owned_sql_fault(", "async def _drop_owned_sql_fault(", 1);
  result = stripRegion(result, "async def _drop_owned_sql_fault(", '@pytest.mark.parametrize(\n    "stage"', 1);
  result = stripRegion(result, "async def _run_owned_route_sql_fault_rolls_back_every_destructive_stage(", "@asynccontextmanager\nasync def _another_real_route(", 6);
  for (const domain of ["partial", "sql"]) {
    const alias = domain === "partial" ? "run_partial_capture_child" : "run_sql_capture_child";
    result = replaceOne(result, "from tests.fixtures.search_route_entry_" + domain + "_capture_probe import (\n    run_capture_child as " + alias + ",\n)\n", "");
  }
  result = replaceOne(result, 'async def test_owned_route_partial_entry_recovers_before_owner_returns(tmp_path):\n    run_partial_capture_child(tmp_path, "partial_entry")\n\n\n', "");
  result = replaceOne(result, 'async def test_owned_route_sql_fault_rolls_back_every_destructive_stage(tmp_path, stage):\n    run_sql_capture_child(tmp_path, stage)\n\n\n', "");
  result = replaceOne(result,
    "async def _run_owned_route_partial_entry_recovers_before_owner_returns(\n    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None\n):",
    "async def test_owned_route_partial_entry_recovers_before_owner_returns(\n    database, route_clock, catalog, budget_evidence, monkeypatch\n):");
  result = replaceOne(result,
    "async def _run_owned_route_sql_fault_rolls_back_every_destructive_stage(\n    database,\n    route_clock,\n    catalog,\n    budget_evidence,\n    monkeypatch,\n    stage,\n    *,\n    capture_evidence=None,\n):",
    "async def test_owned_route_sql_fault_rolls_back_every_destructive_stage(\n    database,\n    route_clock,\n    catalog,\n    budget_evidence,\n    monkeypatch,\n    stage,\n):");
  const expandedContext = "    async with _entry_case(\n        database,\n        route_clock,\n        catalog,\n        budget_evidence,\n        monkeypatch,\n        capture_evidence=capture_evidence,\n    ) as case:";
  for (const [startMarker,endMarker] of [
    ["async def test_owned_route_partial_entry_recovers_before_owner_returns(", "async def test_owned_route_unknown_commit_retains_original_without_finish_or_replay("],
    ["async def test_owned_route_sql_fault_rolls_back_every_destructive_stage(", "@asynccontextmanager\nasync def _another_real_route("]
  ]) {
    const start=result.indexOf(startMarker), end=result.indexOf(endMarker,start+startMarker.length);
    const part=replaceOne(result.slice(start,end),expandedContext,"    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:");
    result=result.slice(0,start)+part+result.slice(end);
  }
  result = replaceOne(result, "async def _install_owned_sql_fault(database, case, stage: _OwnedSqlStage, *, capture_evidence=None):", "async def _install_owned_sql_fault(database, case, stage: _OwnedSqlStage):");
  result = replaceOne(result, "async def _drop_owned_sql_fault(database, trigger, *, capture_evidence=None):", "async def _drop_owned_sql_fault(database, trigger):");
  result = replaceOne(result, "        trigger, tag, fragment = await _install_owned_sql_fault(\n            database, case, stage, capture_evidence=capture_evidence\n        )", "        trigger, tag, fragment = await _install_owned_sql_fault(database, case, stage)");
  result = replaceOne(result, "        await _drop_owned_sql_fault(database, trigger, capture_evidence=capture_evidence)", "        await _drop_owned_sql_fault(database, trigger)");
  return {result, evidenceCounts};
}
export { reconstructCaller };
