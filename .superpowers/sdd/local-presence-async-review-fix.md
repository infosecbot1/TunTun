# Async review correction — ROOT

Initial review: ISSUES / NEEDS FIXES. Important: eventual underlying thread errors were detached if the asyncio wrapper was cancelled. Admission remained safe; no authority bypass. Minor: inherited LangChain warning remains.

ROOT reproduced missing worker diagnostics with four deterministic failing regressions (5e58df, exit1). The actual current-user loader is blocked with an Event and later raises only synthetic data. No native calls. ROOT then added direct synchronous worker-side reporting before re-raising, with terminal acknowledgement in outer finally. Fixed messages only, no exception payload/traceback. Exact expected cancellation requires token cancellation plus exact built-in RuntimeError args. _finished consumes task exception but never logs duplicate errors. Reviewer confirmed this design addresses finding without another future/task.

Production additions beyond initial reviewed package: import logging, _LOGGER = logging.getLogger(__name__), and run() exception clause below. New tests import logging and four cases below. Initial21case gate (a9b25d) passed, one inherited warning. Code remains uncommitted. These changes supersede the original plan's run() body; rest remains unchanged.

## Exact current changed code / lines

```python
   198	                raise RuntimeError("macos_local_presence_busy")
   199	            if self._worker.done():
   200	                self._finished(self._worker)
   201	            else:
   202	                raise RuntimeError("macos_local_presence_busy")
   203	        attempt = _PresenceAttempt()
   204	        terminal = threading.Event()
   205	
   206	        def run() -> LocalConsoleObservation:
   207	            try:
   208	                attempt.check()
   209	                return self._inspector._observe(attempt)
   210	            except BaseException as worker_error:
   211	                # The asyncio wrapper can be cancelled while this thread keeps
   212	                # running. Observe failures here, independently of that wrapper.
   213	                with attempt.lock:
   214	                    acknowledged_cancellation = (
   215	                        attempt.cancelled
   216	                        and type(worker_error) is RuntimeError
   217	                        and worker_error.args == ("macos_local_authentication_cancelled",)
   218	                    )
   219	                if acknowledged_cancellation:
   220	                    _LOGGER.debug("local presence worker acknowledged cancellation")
   221	                else:
   222	                    _LOGGER.error("local presence worker failed")
   223	                raise
   224	            finally:
   225	                terminal.set()
   226	
   227	        worker = asyncio.create_task(asyncio.to_thread(run))
   228	        self._worker = worker
   229	        self._worker_terminal = terminal
   230	        worker.add_done_callback(self._finished)
   231	        try:
   232	            observation = await asyncio.shield(worker)
   233	            attempt.check()
   234	            return observation
   235	        except asyncio.CancelledError as cancelled:
   236	            attempt.cancel()
   237	            try:
   238	                await asyncio.wait_for(asyncio.shield(worker), self._cleanup_seconds)
   239	            except TimeoutError:
   240	                cancelled.add_note("local presence worker drain deadline reached")
   241	            except asyncio.CancelledError:
   242	                cancelled.add_note("local presence worker drain interrupted")
   243	            except RuntimeError as cleanup_error:
   244	                if str(cleanup_error) == "macos_local_authentication_cancelled":
   245	                    cancelled.add_note("local presence worker acknowledged cancellation")
   246	                else:
   247	                    cancelled.add_note("local presence worker ended with a cleanup failure")
   248	            except Exception:
   335	
   336	    lp.MacOSLocalUserPresenceVerifier(
   337	        localized_reason="test", timeout_seconds=1.0, evaluator=evaluate
   338	    ).verify()
   339	    assert calls == [("test", 1.0)]
   340	
   341	
   342	@pytest.mark.asyncio
   343	@pytest.mark.parametrize("cancel_wrapper", [False, True])
   344	async def test_detached_worker_failure_is_reported_once_without_private_details(
   345	    monkeypatch, caplog, cancel_wrapper
   346	):
   347	    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
   348	    loop = asyncio.get_running_loop()
   349	    entered = asyncio.Event()
   350	    release = threading.Event()
   351	    caplog.set_level(logging.DEBUG, logger=lp.__name__)
   352	
   353	    def failing_probe() -> str:
   354	        loop.call_soon_threadsafe(entered.set)
   355	        release.wait()
   356	        raise ValueError("private authentication detail")
   357	
   358	    monkeypatch.setattr(adapter._inspector, "_current_user_loader", failing_probe)
   359	    task = asyncio.create_task(source(proposal, auth))
   360	    worker = None
   361	    terminal = None
   362	    try:
   363	        await asyncio.wait_for(entered.wait(), 2)
   364	        worker = adapter._worker
   365	        terminal = adapter._worker_terminal
   366	        assert worker is not None and terminal is not None
   367	        (worker if cancel_wrapper else task).cancel()
   368	        with pytest.raises(asyncio.CancelledError):
   369	            await task
   370	        with pytest.raises(RuntimeError, match="busy"):
   371	            await source(proposal, auth)
   372	    finally:
   373	        release.set()
   374	        if terminal is not None:
   375	            assert await asyncio.to_thread(terminal.wait, 2)
   376	        if worker is not None:
   377	            await asyncio.gather(worker, return_exceptions=True)
   378	    records = [record for record in caplog.records if record.name == lp.__name__]
   379	    assert [(record.levelno, record.getMessage()) for record in records] == [
   380	        (logging.ERROR, "local presence worker failed")
   381	    ]
   382	    assert all(record.exc_info is None for record in records)
   383	    assert "private authentication detail" not in caplog.text
   384	    assert records[0].thread != threading.get_ident()
   385	    assert native.reply is None and issued == [] and issued.attempted == []
   386	
   387	
   388	@pytest.mark.asyncio
   389	async def test_detached_expected_cancellation_is_not_reported_as_failure(monkeypatch, caplog):
   390	    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
   391	    loop = asyncio.get_running_loop()
   392	    entered = asyncio.Event()
   393	    release = threading.Event()
   394	    caplog.set_level(logging.DEBUG, logger=lp.__name__)
   395	
   396	    def blocked_probe() -> str:
   397	        loop.call_soon_threadsafe(entered.set)
   398	        release.wait()
   399	        return "alice"
   400	
   401	    monkeypatch.setattr(adapter._inspector, "_current_user_loader", blocked_probe)
   402	    task = asyncio.create_task(source(proposal, auth))
   403	    worker = None
   404	    terminal = None
   405	    try:
   406	        await asyncio.wait_for(entered.wait(), 2)
   407	        worker = adapter._worker
   408	        terminal = adapter._worker_terminal
   409	        assert worker is not None and terminal is not None
   410	        worker.cancel()
   411	        with pytest.raises(asyncio.CancelledError):
   412	            await task
   413	    finally:
   414	        release.set()
   415	        if terminal is not None:
   416	            assert await asyncio.to_thread(terminal.wait, 2)
   417	        if worker is not None:
   418	            await asyncio.gather(worker, return_exceptions=True)
   419	    records = [record for record in caplog.records if record.name == lp.__name__]
   420	    assert [(record.levelno, record.getMessage()) for record in records] == [
   421	        (logging.DEBUG, "local presence worker acknowledged cancellation")
   422	    ]
   423	    assert all(record.exc_info is None for record in records)
   424	    assert native.reply is None and issued == [] and issued.attempted == []
   425	
   426	
   427	@pytest.mark.asyncio
   428	async def test_cancel_error_without_attempt_cancellation_is_reported_as_failure(
   429	    monkeypatch, caplog
   430	):
   431	    native, adapter, source, proposal, auth, issued = compose(monkeypatch)
   432	    caplog.set_level(logging.DEBUG, logger=lp.__name__)
   433	
   434	    def failing_probe() -> str:
   435	        raise RuntimeError("macos_local_authentication_cancelled")
   436	
   437	    monkeypatch.setattr(adapter._inspector, "_current_user_loader", failing_probe)
   438	    with pytest.raises(RuntimeError, match="^macos_local_authentication_cancelled$"):
   439	        await source(proposal, auth)
   440	    records = [record for record in caplog.records if record.name == lp.__name__]
   441	    assert [(record.levelno, record.getMessage()) for record in records] == [
   442	        (logging.ERROR, "local presence worker failed")
   443	    ]
   444	    assert all(record.exc_info is None for record in records)
   445	    assert native.reply is None and issued == [] and issued.attempted == []

```

