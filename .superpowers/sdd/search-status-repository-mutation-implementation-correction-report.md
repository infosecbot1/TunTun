# Retained-new allocation integrity correction

Root adjudication47684841 accepts independent review74498da3's sole I1.
V1 is not accepted; original patch9ea2acc2, frozen manifest and v1 source/report
snapshots are preserved. Correction started only after persistence35061 was
observed terminal0/d29981 (62pass incl both257 paging cases,357.96s).

Genuine RED17095 terminal1/1782f0: missing watermark; watermark9 versus retained
sequence10; sufficient watermark10 with orphan active retained metadata. All3
reported DID NOT RAISE. Actual handoff/owner/SQLCipher/UoW fixtures, no source
writer doubles or fabricated terminal success. All cases retain full immediate
no-write and terminal rollback/cursor assertions.

Start now reopens the greatest retained new index only, using existing bounded
materializing reads and row parser, exact household, existing index-owner checks,
then authentic source proof before any INSERT. Never repairs/resets/deletes a
watermark. Cross-table operation UUID rejection remains in place.

GREEN99845 terminal0/239dd9: complete72 mutation tests pass,1 inherited warning,
37.03s. Fresh Ruff2ac615 and format5d1cfc clean all3; mypy69451 terminal0/d31cfb
clean repository, inherited unused configuration notes. One format-diff gate
83ba8b exit1 identified only new-test formatting; applied via apply_patch.

Correction delta implementation-correction.patch SHA b1e5bd23.
Full original-dirty-before/final-v2 delta implementation-final-scoped-v2.patch
SHA765d06b4 includes all three full files. New source manifest
implementation-frozen-v2.sha256 records repositoryba4607bd, mutation0c57d56c,
persistence7e71c3c0. Final corrected persistence94554 terminal0/3d13d3:
62pass,1warning,410.41s including both257 paging cases. Accepted bridge/transaction
48242 terminal0/a5812a:108pass,1warning,18.29s. Final frozen post-format mutation
4169 terminal0/818e44:72pass,1warning,39.76s. Every runtime handle is terminal.
Main implementation-report.md and final-verification.txt retain the final evidence;
root independently owns fresh verification and bounded acceptance.

Reused-turn coexistence is a named actual production coupling test requirement,
not a second v1 defect or permission to invent durable turn uniqueness. No broader
historical scan, positive terminal/replacement route, source writer or production
activation is added. All remaining full-writer/Task3/Phase1 obligations persist.
