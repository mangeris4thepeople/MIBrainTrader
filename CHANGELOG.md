# MIBrain Changelog

Weekly review entries. Each change lists the numbers behind it. Paper account only.

## 2027-01-02 (week 2026-W53, Dec 28 to Dec 31)

**No scoring, size or filter changes. Three fixes to how exits and blocks are handled, because a time stop sale failed and the ledger called it a win. No risk limit touched.**

The numbers:
- Week P&L $-363.22 vs a $400 target (4 trading days, Jan 1 closed). Equity $96,140.02 to $95,776.80 (-0.38%). Since start $-4,223.20 over 45 days.
- S&P 500 (SPY) Dec 24 close 740.23 to Dec 31 close 723.41, -2.27% (the tally says -2.11%), down all four days, -1.16% and -1.02% on Dec 30 and 31. About $24,300 was in stocks, so the market alone was worth about $-550. The account lost $363, so the picks did about $190 better than the market. The market explains the losing week.
- The 11 stocks held all week netted about $0 from Dec 24 to Dec 31. The whole loss is the two stop losses.
- Opened 0 (the only 75+ signals were BORR, held back by the sector cap and the red-day brake, and stocks already owned).
- Closed, corrected: 2, both stop losses, 0 wins. BLBD (score 78) $-164.00, CMCT (score 88, 1% size) $-100.48. CMCT ran from 5.63 to 7.21 in the week before, then gave it all back. Realized $-264.48.
- The tally shows 3 closed and 1 win because it counted AN (time stop, $+10.20) as closed on Dec 28. It was not: see fix 1. AN is still held, 16 shares, $-39.20 at the Dec 31 close.
- Lifetime closed, corrected: 44, 7 wins, 37 losses (16%). Average win $+253.97 vs average loss $-163.39, so the break-even win rate is about 39%.
- Buys under the Dec 5 rules (75+): 13 filled, 6 closed (1 win, LMND), realized $-400.74, 7 open together about $+210 at the Dec 31 close. About $-190 overall on roughly $22,000. Still under 10 closed in every slice.

Blocked buys (10 logged, really 1 stock). Move from the Dec 28 close to the Dec 31 close (Yahoo daily prices), SPY -2.05% over the same days:
- BORR 88 to 93 (Energy, held GPRE and MTDR): sector cap 4 days, red-day brake 2 days. 4.85 to 4.67, -3.7%. At 1% size that is about $35 saved. Helped, a little.
- The other 4 red-day brake blocks were ESOA and TEAM, which the account already owns, so they would never have been bought. Counting them overstated the brake (fix 3).
- Cooldown did not fire.

Slices: only 2 trades closed this week, so no slice gains evidence. 85+ at 1% size since Dec 19: 4 buys, 1 closed (CMCT $-100.48). The Dec 19 readings stand.

Fix 1 (exits, bots/alpaca.py and bots/trader.py): a time stop sale that fails is no longer written down as closed.
- What happened: on Dec 28 the 45 day time stop for AN cancelled its stop and target orders, then asked Alpaca to sell straight away. Cancels take a moment, so the sale was most likely refused because the shares were still held by the stop order. The code did not check, wrote "closed, $+10.20" to the ledger and stopped tracking AN. AN has been held since with no 45 day exit, and most likely without its 8% stop.
- Now close_position() waits up to 15 seconds for the cancels to clear before selling and returns the result. exits() only records a close and stops tracking a stock when the sale went through; otherwise it logs "EXIT FAILED" and tries again on the next run.

Fix 2 (reconciler, bots/trader.py): a stock that is held but no longer tracked is picked up again from its last "opened" ledger entry, so the time stop and insider sale exits work on it. AN will be time stopped (50 days held) at the first market hours run, Jan 4. Stocks with no opened entry, the SPAC leftover SCQC and SCQCW that Doug chose to keep, are left alone. data/trades.jsonl: the Dec 28 AN line is now "close_failed" with a note, so it no longer counts as a closed win.

Fix 3 (block log, bots/trader.py): on a red day the brake no longer logs stocks already owned as blocked buys. This only changes the count; no buy decision changes.

Considered and NOT applied: no scorer weight, minimum score, size or filter change. Two closed trades is not evidence, the market explains the week, and the one real block helped. Hard limits unchanged (paper only, 8% stop, 25 positions, 6 buys a day, 3% loss halt, red-day brake, sector cap 2, 1.5% entry cap).

Tests: tests/test_rules.py checks a refused sale is not recorded and stays tracked, a good sale is recorded, an untracked held stock with an opened entry is tracked again and time stopped, the SPAC leftover and a properly closed stock are not, the red-day brake skips stocks already held in the block log, and close_position() waits for cancels before selling. python -m pytest -q, 35 passed.

## 2026-12-26 (week 2026-W52, Dec 21 to Dec 25)

**No changes. Only one trade closed this week, nothing new reaches 10 closed trades in any slice, and the market explains nearly all of the gain.**

The numbers:
- Week P&L $+496.11 vs a $500 target. The tally counts Dec 25 as a trading day, but markets were closed for Christmas, so on the 4 real trading days the target was $400 and the week beat it. Equity $95,643.91 to $96,140.02 (+0.52%). Since start $-3,859.98 over 41 days.
- S&P 500 (SPY) Dec 18 close 727.39 to Dec 24 close 740.23, +1.76%. With roughly $25,000 in stocks, the market alone was worth about $+440, so the picks added only about $+60 on top. The market explains the week.
- Opened 4 that filled: MTDR 90, CMCT 88, TSM 85, ESOA 90 (all 1% size under the 85+ rule, all open, together $+233.66 at the Dec 24 close; CMCT alone $+160). GLSI 75 did not fill inside the 1.5% cap and was cancelled (it closed Dec 24 at 15.88 vs the 15.55 limit, so the cap cost little).
- Closed 1: LMND (score 80) hit its 20% take profit, $+379.95. 1 win, 0 losses.
- Lifetime closed 42: 7 wins, 35 losses (17%). Average win $+253.97 vs average loss $-165.17, so the break-even win rate is about 39%.
- Buys under the Dec 5 rules (75+), 13 filled: 4 closed (CLF, CTRN, DAKT stop losses, LMND take profit, together $-136), 9 open (together about $+438 at the Dec 24 close). About $+300 overall. Encouraging, still too few to judge.

Blocked buys (15 this week, all sector cap). Move from the first block day close to the Dec 24 close (Yahoo daily prices), SPY over the same days in brackets:
- Banks (COFS, RBCAA from Dec 21; UBCP from Dec 22; held CUBI and NTB): COFS +0.8%, RBCAA +0.7% (SPY +1.2%), UBCP -0.3% (SPY +1.6%).
- Energy (BORR 93 from Dec 22; held GPRE and MTDR): -2.4% (SPY +1.6%).
- Brokers (SF, blocked Dec 21 only, before the SPAC sector fix): +0.9% (SPY +1.2%).
- At normal sizes these blocked buys would have netted roughly $0. All five trailed SPY. The cap neither helped nor hurt in dollars this week.
- Red-day brake and cooldown did not fire (SPY never fell 1% in a day).

Slices: every slice touched this week has 0 or 1 closed trades, so the Dec 19 readings stand. The 85+ size cut has 4 buys since Dec 19 (MTDR, CMCT, TSM, ESOA), none closed yet.

Considered and NOT applied: no scorer weight, minimum score, size or filter change. No slice has new evidence (10+ closed trades) pointing anywhere, and the hard limits (paper only, 8% stop, 25 positions, 6 buys a day, 3% loss halt, red-day brake, sector cap 2, 1.5% entry cap) are unchanged.

Tests: no code changed. python -m pytest -q, 28 passed.

## 2026-12-22, later the same day (Doug picked option 2 on the SPAC leftover)

**One change: blank check shells (SEC code 6770, SPACs) are now their own sector instead of "Brokers and asset managers". No risk limit touched.**

- Why: the Oct 30 SPAC leftover (SCQC and SCQCW, about $1,480) counted as 2 broker positions, so the 2 per sector cap has turned down every broker buy since mid November (23 blocks: GLXY, SF, BULL, JYNT, and SF again on Dec 21). That was an accident of labeling, not a rule anyone chose. Doug chose to keep the SPAC and fix the label.
- What the blocks did so far (from the Dec 19 and Dec 22 checks): GLXY -18.3% from its first block, JYNT -4.2%, BULL +0.5%, SF +1.7% then +1.3% this week. So the accidental block mostly helped. Expect broker buys to start again from the next run (SF is still signaling at 75).
- Code: bots/sectors.py bucket() returns "Blank check shells (SPACs)" for 6770. Other 67xx codes stay brokers. sectors_for() now refreshes any cached sector that no longer matches bucket(), so data/sectors.json moved SCQC, SCQCU and SCQCW to the new sector (no other ticker changed).
- The sector cap is still 2 per sector, including the new SPAC sector.
- To undo: delete the 6770 line in bucket().
- Tests: tests/test_rules.py checks 6770 is its own sector and other 67xx stay brokers, stale cached sectors get refreshed, holding both SPAC halves no longer blocks a broker buy, and a third SPAC is still blocked by the cap. python -m pytest -q, 28 passed.

## 2026-12-22 (week 2026-W52 so far, Dec 21 to Dec 22, run by hand)

**No changes. Two trading days and one closed trade is not evidence for anything.**

The numbers:
- Week P&L $+200.42 vs a $200 target (2 trading days at $100 a day). Equity $95,643.91 to $95,844.33 (+0.21%). Since start $-4,155.67 over 38 days vs $3,800.
- S&P 500 (SPY) Dec 18 close 727.39 to Dec 22 close 728.70, +0.18% (Mon +0.4%, Tue -0.5%). With roughly $25,000 in stocks the market alone was worth about $+45, so the picks did about $150 better than the market, almost all of it LMND.
- Opened 1: MTDR 90 on Dec 21 (senior exec plus 2 other buyers, Energy, 1% size under the 85+ rule), open $+28.04. Closed 1: LMND (score 80) hit its 20% take profit, $+379.95. 1 win, 0 losses.
- Lifetime closed 42: 7 wins, 35 losses (17%). Average win $+253.97 vs average loss $-165.17, so the break-even win rate is about 39%.

Blocked buys (7 this week, all sector cap). Move from the Dec 18 close to the Dec 22 close, SPY +0.18% over the same days:
- Banks (COFS 2 days, RBCAA 2 days, UBCP): COFS -1.0%, UBCP +4.5% (one day, Dec 21 to Dec 22 alone it went 14.74 to 15.96, +8.3%). RBCAA price not reachable.
- Brokers (SF): +1.3%. Still blocked by the SPAC leftover issue noted Dec 19, still left for Doug.
- Energy (BORR 93, blocked Dec 22 once MTDR filled the second Energy slot): no later close yet.
- Mixed, small moves, two days. Red-day brake and cooldown did not fire.

Slices: the 85+ size cut from Dec 19 has one new trade (MTDR, open). Nothing new reaches 10 closed trades in any slice this week, so every slice reading from Dec 19 stands as is.

Tests: no code changed. python -m pytest -q, 24 passed.

## 2026-12-19 (week 2026-W51, Dec 14 to Dec 18)

**One change: buys scoring 85+ are now 1% of equity instead of 2%. No risk limit touched.**

The numbers:
- Week P&L $-435.36 vs a $500 target (5 trading days). Equity $96,079.27 to $95,643.91 (-0.45%). Since start $-4,356.09 over 36 days vs $3,600.
- S&P 500 (SPY) Friday to Friday close 705.29 to 727.39, +3.11%. Mon and Tue fell about 0.8% each, then Wed to Fri rallied (+1.1%, +3.3%, +1.1%). About $22,500 to $25,000 was in stocks, so the market alone would have added roughly $+700 to $+800. The account lost $435, so the picks trailed the market by roughly $1,100 to $1,200. The market does not explain this week.
- Opened 7 (GRNT 78, BLBD 78, DAKT 75, LMND 80, SCM 75 filled; NMM 75 and CMCL 83 did not fill inside the 1.5% cap and were cancelled), closed 9: 2 wins, 7 losses (22%).
- Exits: 4 stop losses on Mon to Thu, mostly in the two down days (CLF $-154.86, CTRN $-190.23, KYN $-227.90, DAKT $-171.12), and 5 time stops on old pre-Dec 5 buys (LRN $+15.12, UTMD $+47.70, FCPT $-71.34, ROL $-2.16, STRZ $-70.33). Average win $+31.41 vs average loss $-126.85, realized $-825.12, open P&L $+452.78 (LMND $+315, SCM $+136, GPRE $+102).
- Lifetime closed 41: 6 wins, 35 losses (15%). Average win $+232.97 vs average loss $-165.17, so the break-even win rate is about 41%.

Buys under the Dec 5 rules (75+, all 2%): 9 filled, 3 closed (0 wins), together $-88 on about $17,000 (-0.5%), 2.9 points behind SPY on average. Still too few to judge the 75 bar.

Slices (lifetime, every filled buy, closed plus open marked at the Dec 18 close; vs SPY over the same days; Yahoo daily prices):
- 65 to 74: 20 buys, 3 wins in 18 closed, -5.8% per dollar, 2.3 points behind SPY. Already removed Dec 5.
- 75 to 84: 19 buys, 3 wins in 12 closed, +0.6% per dollar, 1.1 points ahead of SPY, 8 of 19 beat it.
- 85+: 13 buys, 0 wins in 11 closed, -6.6% per dollar, 4.3 points behind SPY, 4 of 13 beat it. First time this band has 10 or more closed trades.
- Senior exec at 75+: 22 buys, 1 win in 17 closed, -4.7% per dollar, 2.2 points behind SPY. Directors at 75+: 8 buys, 2 wins in 5 closed, +1.2% (under 10 closed).

Change 1 (size by score): size_pct_by_score is now [(85, 0.01), (75, 0.02)] in bots/common.py, so a buy scoring 85+ gets 1% of equity and 75 to 84 keeps 2%.
- 85+ now clears the 10 closed trades bar: 0 for 11 closed, -6.6% per dollar, while 75 to 84 is +0.6%. A higher score has not meant a better trade on any measure.
- Replay at today's equity: the 13 buys in the band at 2% each come to about $-1,643; at 1% about $-821, so about $820 less loss.
- This only shrinks risk. 85+ buys are still taken, so if the band turns around it still counts. To undo, set it back to [(75, 0.02)].
- size_pct() now reads the table highest floor first, so the order in RISK cannot pick the wrong size. Tests: tests/test_rules.py checks 85+ is 1%, 75 to 84 is 2%, no score ever gets more than 2%, and the table order does not matter.

Tested and NOT applied:
- Cut the senior exec bonus from +15 to +8 or +10 (rechecked as planned last week, now against SPY). It would have skipped the low scoring senior buys (75 to 81), which together were about even: with +8 the 10 skipped buys made $+36 (ENPH $+402, LMND $+316, SCM $+140 among them) and the 22 kept lost $-2,261. The losing senior buys are the 85+ ones (12 of the 13 buys at 85+ are senior execs), which Change 1 already sizes down. Cutting the bonus would remove the wrong trades.
- Extra points for several buyers (cluster +10 to +20): at 75+ cluster buys did -3.4% per dollar (22 buys, 2 wins in 16 closed) vs -2.0% for single buyers (10 buys, 7 closed). The single side is under 10 closed, and most cluster buys are also the 85+ buys, so this overlaps Change 1. No change.
- Stops, take profit, red-day brake, cooldown, money cap, sector cap: no change (see blocks below).

Blocked buys (33 this week, 221 lifetime). Move from the first block day close to the Dec 18 close; SPY over the same days in brackets:
- Sector cap, banks (COFS, RBCAA, EQBK; held CUBI and NTB): -0.9%, -2.7%, -0.6% (SPY +5.6%, +4.5%, +1.1%). Helped.
- Sector cap, retail (TMS): -11.6%. Helped.
- Sector cap, brokers (GLXY 4 days, SF 5 days): GLXY +22.0% from Dec 14, SF +1.1% (SPY +4.3%). Hurt this week.
- Cooldown (CLF, MTDR, SCM): CLF +17.5%, MTDR +1.8%, SCM +2.9% (SCM was bought Dec 17 when the cooldown ran out). Hurt this week, mostly CLF, in a week SPY rose 4.3%. Three stocks is not evidence; earlier weeks every checked cooldown block fell.
- Red-day brake: did not fire (SPY never fell 1% in a day).

Found, NOT changed (needs Doug's call): the only "broker" the account holds is the leftover SPAC from Oct 30 (SCQCU, now split into SCQC and SCQCW, about $1,480, SEC code 6770 blank check). Its two halves count as 2 positions in "Brokers and asset managers", so the sector cap has blocked every broker buy since mid November (22 blocks: GLXY, SF, BULL, JYNT). Over their whole span those blocks mostly helped (GLXY -18.3% from its first block on Nov 18, JYNT -4.2%, BULL +0.5%, SF +1.7%), so fixing it now would not have made money. Options: sell the SPAC leftover, or give SEC code 6770 its own sector. Either one opens the door to broker buys again, which is why it is left for Doug.

Tests: python -m pytest -q, 24 passed.

## 2026-12-12 (week 2026-W50, Dec 7 to Dec 11)

**No changes. The market explains most of the loss, every blocked buy that could be checked fell, and the one slice that looks bad loses most of its gap once the market is taken out.**

The numbers:
- Week P&L $-1,230.98 vs a $500 target (5 trading days). Equity $97,310.25 to $96,079.27 (-1.27%). Since start $-3,920.73 over 31 days vs $3,100.
- S&P 500 (SPY) Friday to Friday close 728.08 to 705.29, -3.13%. Dec 10 alone was -2.9% (724.75 to 703.50). About $30,900 of the $96,000 was in stocks (16 positions at Friday close), so a market move of -3.13% on that money is about $-970. The account lost $-1,231, so the market explains roughly four fifths of the week; the picks trailed by about $260.
- Opened 5 (CUBI 75, CTRN 78, CLF 100, TEAM 80, API 75 which did not fill and was cancelled), closed 4: 0 wins, 4 stop losses. Average loss $-186.43, realized $-745.73, open P&L $-275.56.
- Three of the four stop losses were buys from before the Dec 5 rule change, scored under 75: OCFC 70 ($-120.35), SCM 68 ($-122.72), EPSN 70 ($-146.30). The fourth was MTDR 95 from Nov 6 ($-356.36, gapped through its $46.11 stop and filled at $44.28).
- Lifetime closed 32: 4 wins, 28 losses (12%). Average win $+333.75 vs average loss $-174.75, so the break-even win rate is about 34%.

Buys made under the new rules (75+, all 2%) so far: CUBI, CTRN, CLF, TEAM, all open, together $-244 on $7,636 (-3.2%) at Friday close while SPY fell 2.6% over CUBI's hold, rose 0.3% over CTRN's, and was flat for the two Friday buys. Four open trades in one down week is not enough to judge the 75 bar or the 2% size. The Dec 5 plan to give those about two weeks stands.

Blocked buys (29 this week, 188 lifetime): every block that could be price checked was a stock that fell. Move from the block day close to the Friday Dec 11 close (Yahoo daily prices):
- Red-day brake 13 blocks on 7 stocks: TMS -13.1%, GLXY -15.2%, BULL -6.3%, TEAM -4.9%, CLF -3.9%, JBS -3.5%, CUBI -2.2%. Average -7.0%. Helped. (CLF and CUBI were bought anyway on a later day, at lower prices.)
- Sector cap 10 blocks: GLXY -15.2%, BULL -6.3%, CUBI -2.2% (the Dec 11 blocks on TMS, TISI, SF have no later close yet). Helped.
- Cooldown 6 blocks: TMS -13.1%, TEAM -4.9% (SCM blocked Dec 11, no later close yet). Helped.

Slices (lifetime, closed plus open marked at the Dec 11 close, per dollar bought):
- 65 to 74: 22 buys, 1 win in 16 closed, -5.2%. Already removed on Dec 5.
- 75 to 84: 14 buys, 3 wins in 8 closed, -0.4%. 85+: 13 buys, 0 wins in 8 closed, -5.4%. 85+ is still under 10 closed and has been sized down to 2% already.
- Senior exec at 75+: 19 buys, 1 win in 12 closed, -4.8%. Directors at 75+: 9 buys, 2 wins in 4 closed, about +1.6%. This is the one slice at 75+ with 10 or more closed trades.

Tested and NOT applied:
- Cut the senior exec bonus from +15 to +8 (same as a director). A replay on all 75+ buys would have skipped 13 senior exec buys worth $-1,275 together, including both big winners in the slice (ENPH $+402, STRZ $+170 open). But against SPY over the same days, senior exec buys at 75+ trailed the market by only about 1.3 points on average; most of their loss is the market falling while they were held. Directors beat the market by about 3.4 points, but on 9 buys with only 4 closed. The gap is not yet clear of noise, and the scorer already cut this bonus once (20 to 15 on Nov 21). Recheck next week with market adjusted numbers.
- Other score parts at 75+ (cluster buyers, buy size, freshness): every bucket lost money per dollar, none stood out from the others by more than a few points, and most are under 10 closed. No change.
- Stops, take profit, red-day brake, sector cap, cooldown, money cap, sizes: no evidence against any of them this week, and every checked block helped.

Tests: no code changed. python -m pytest -q, 22 passed.

## 2026-12-05, later the same day (Doug asked for more tweaks, few enough to test)

**One more change: every buy is now 2% of equity (85+ was 3%). Tested ideas that did not hold up were left out.**

Method: daily prices (Yahoo, Oct 23 to Dec 4) for all 43 filled buys, replayed day by day with the 8% stop and 20% target. The baseline replay matches the real ledger closely (for example SRRK $+292 vs $+285, DINO $-237 vs $-238, INTC $-240 vs $-249).

Change 2 (size): size_pct_by_score is now [(75, 0.02)], so a score of 85+ no longer gets a bigger bet.
- 85+ on 12 buys: 0 wins in 7 closed, -4.1% per dollar. 75 to 84 on 11 buys: +1.0%. A higher score has not meant a better trade.
- Replay on the 23 buys at 75+: $-866 at the old sizes, $-435 with 85+ at 2%.
- Under the usual 10 closed trades bar, but it only shrinks risk, and Doug asked for more changes.

Tested and NOT applied:
- Move the stop to the buy price once a stock is up 6, 8, 10 or 12%: replay on 75+ gave $-795, $-1,141, $-1,300, $-902 vs $-866 baseline. No pattern, no change.
- Extra points when several insiders buy the same stock: on 75+, those buys did -1.6% per dollar (15 buys, 1 win in 8 closed) vs -1.2% for single buyers. Group buys were not better here, no change.
- Sell a stock not up X% after N days: helps at 3 to 4 days and hurts at 7 to 8 (75+ with 2% sizes: 3 days and +2% gives $-15, 8 days and +2% gives $-667, vs $-435). The result flips with the setting, which points to noise on 23 trades. Kept on the list to recheck with more trades.

Two things changed today (minimum score 75, every buy 2%). Nothing else will change until these have about two weeks of trades to judge.

**One change: minimum score to buy raised from 65 to 75. No risk limit touched.**

The numbers:
- Week P&L $-297.40 vs a $400 target (4 trading days). Equity $97,607.65 to $97,310.25 (-0.30%). Since start $-2,689.75 over 26 days vs $2,600.
- S&P 500 (SPY) Friday to Friday close 728.32 to 728.08, about flat (the tally says -0.10%). Friday alone -1.5%. The market does not explain the losing week; the account trailed it by about 0.3 points.
- The bot traded in market hours again this week (8 buys, first buys since Nov 13).
- Closed 8: 1 win (BBTX take profit $+262.50), 7 stop losses. Three of those stops (BPRE, CRBG, INTC, $-490.84) actually filled Nov 20 to 25 and were only written to the ledger on Dec 2. New stop losses this week: TBBK $-138.26, TEAM $-111.96, TMS $-214.59, NTHI $-150.42.
- Lifetime closed 28: 4 wins, 24 losses (14%). Average win $+333.75 vs average loss $-172.81, so the break-even win rate is about 34%.

Change 1 (minimum score): min_score_to_buy 65 to 75 in bots/common.py, and the 1.5% size tier for 65 to 74 is removed.
- The 65 to 74 band is now the only score band with 10 or more closed trades: 13 closed, 1 win, $-1,317 realized. On all 20 filled buys in the band (closed plus open marked at Friday close): $-1,462 on $29,222 bought, -5.0% per dollar. Split: 65 to 69 -7.1% (8 buys, 0 wins in 6 closed), 70 to 74 -3.6% (12 buys, 1 win in 7 closed).
- The 75 to 84 band on 11 buys: $+214 on $21,788, +1.0% (3 wins in 8 closed). 85+ on 12 buys: $-1,450 on $35,364, -4.1% (0 wins in 7 closed).
- This week 6 of the 8 buys scored 65 to 73 (TMS, EPSN, SCM, TEAM, NTB, NTHI): $-624, three of them stopped out within 1 to 2 days. The two buys at 75+ (GPRE 85, JBS 83) are $+57 open. Replayed, the week would have been about $+327 instead of $-297.
- Replayed on all 43 filled buys since Oct 28: skipping the 20 under 75 removes $1,462 of the $2,698 loss and cuts the money used by about a third.
- This is the "buy only 75+" idea first proposed on Nov 14. It now has 13 closed trades behind it. To undo, set min_score_to_buy back to 65 and restore (65, 0.015).
- Tests: tests/test_rules.py checks the new bar and sizes, checks a score of 70 never places an order, and checks no hard limit was loosened.

Blocked buys (12 this week, 159 lifetime):
- Sector cap 6 (GLXY 3 times, BBCI 3 times). GLXY closed 12.44 on Dec 2, the first block, and 10.36 on Dec 4, -16.7%. Helped.
- Red-day brake 6, all on Dec 4 (SPY down 1.0% to 1.3% at run time, closed -1.5%): GLXY, BBCI, CWBC, NBBK, plus GPRE and JBS on a second insider's filing (both were bought anyway on another filing). Not price-checked: the bulk price download was refused by this session's permissions, only SPY and GLXY were pulled.
- Cooldown 0, money cap 0.

Not changed, and why:
- 85+ band: 0 wins in 7 closed, -4.1% per dollar. Under 10 closed, so not evidence yet. First in line to look at next week.
- Senior exec bonus (+15): 13 closed, 1 win. Both senior exec buys after the Nov 21 trim scored 65 (TEAM, NTHI) and lost; the new bar of 75 already removes buys like these, so a second cut now would double count.
- Stops, take profit, sizes for 75+, sector cap, red-day brake, cooldown, money cap: no new evidence against any of them; every block that could be price-checked helped.

## 2026-11-28 (week 2026-W48, Nov 23 to Nov 27)

**No changes. The network never ran while the market was open, so there is no new trading data to tune on.**

The numbers:
- Week P&L $+798.49 vs a $400 target (4 trading days; Thanksgiving closed, Friday a half day). Equity $96,809 to $97,608 (+0.82%). Since start $-2,392.35 over 22 days vs $2,200.
- S&P 500 (SPY) Friday to Friday close +5.53%. The account rose about 4.7 points less than the market, because only about $25,000 of the $97,600 is in stocks (13 positions) and no new buys were made.
- Opened 0, closed 0, blocked 0. All of the week's gain is the 13 positions held over from before (open P&L $+96 on them at Friday close). Lifetime unchanged: 20 closed, 3 wins, 17 losses (15%), average win $+357.50 vs average loss $-178.90.

Why nothing traded:
- All 75 scheduled runs from Nov 23 to Nov 28 started between 22:18 and 07:00 UTC, after the 21:00 UTC close. GitHub delivered the daytime starts (13:37 to 20:26 UTC) 5.5 to 11.5 hours late; Monday's starts arrived Tuesday 01:11 to 07:00 UTC. Each one found the market closed and stopped, as designed for a private repo.
- The bot still scored filings at night: on Nov 28 alone 27 candidates cleared the bar of 65 (for example RMIX 83, AFCG 83, SEI 80, FUN 78, OFRM 78, TEAM 75). None could be bought.
- Money cap was not the reason: about $25,000 was in stocks, under the $40,000 cap.

Not changed, and why:
- Scorer weights, minimum score, sizes, filters: zero trades closed or opened this week, so no slice has new evidence. Senior exec is still the only slice with 10 or more closed trades (11 closed, 1 win), already trimmed last week, and that trim has not been tested yet.
- Red-day brake, sector cap, cooldown, money cap: none fired this week (no in-hours runs), nothing to judge. Public price data was not reachable from the review, so the missed candidates were not price-checked.
- Proposed to Doug, NOT applied (needs his OK, it changes the GitHub schedule, not the trading rules): add about 19 overnight and morning start times (03:07 to 13:04 UTC, off minutes) so that a 5 to 12 hour GitHub delay still lands some starts in market hours. On-time arrivals find the market closed and exit in seconds, roughly 400 extra Actions minutes a month. Other options: make the repo public (unlimited minutes, the always-on loop already exists) or trigger runs from an outside scheduler.

## 2026-11-21 (week 2026-W47, Nov 16 to Nov 20)

**Two changes: one scorer weight, one reporting fix. No risk limit touched.**

The numbers:
- Week P&L $-3,382.89 vs a $500 target (5 trading days). Since start $-3,190.84 over 18 days vs $1,800. Equity $96,809.
- S&P 500 (SPY) Friday to Friday close: 754.37 to 689.81, about -8.6% (the tally said -5.63% because Nov 16 and 17 had no runs). Account -3.4%, so it fell about 5 points less than the market. The market explains the losing week.
- Closed 9 this week, all stop losses (0 wins). Opened 0. Lifetime closed 20: 3 wins, 17 losses (15%). Average win $+357.50 vs average loss $-178.90, so the break-even win rate is about 33%.
- All 34 filled buys (closed plus open, marked Nov 20): $-3,043 on $71,415 bought (-4.3%). Measured against SPY over the same days they did +1.2 points better on average, 17 of 34 beat it.

Blocked buys and whether they helped (public daily closes, from the day of the first block to Nov 20):
- Red-day brake 96 blocks (55 stock days): those stocks fell 4.0% on average, 4 of 55 rose. Helped.
- Sector cap 32 blocks (31 stocks): fell 7.3% on average, none rose. Helped.
- Money cap 16 (16 stocks): fell 8.9% on average, none rose. Helped.
- Cooldown 3 (ASPE, TEAM): fell 1.7% on average. Helped a little.

Change 1 (scorer weight): senior exec bonus +20 to +15 in bots/scorer.py.
- Senior exec is the only slice with 10 or more closed trades: 11 closed, 1 win, $-1,654 realized, open $-714.
- Per dollar on all filled buys: senior exec 20 buys, -5.2% ($-2,501 on $48,386). Directors 12 buys, -2.3% ($-445 on $19,540). Against SPY over the same days: senior exec 0.0 points, directors +3.0.
- The extra points pushed senior exec buys into the 85+ band, which gets the biggest size (3%). That band is 0 for 11 (6 closed, 5 open), -6.3% per dollar, and made up $2,043 of the $3,043 total loss. The 75 to 84 band did -0.9%.
- Effect: a CEO or CFO buy that scored 85 to 89 now scores 80 to 84 and is sized 2% instead of 3%; one that scored 65 to 69 now falls under 65 and is skipped. Replayed on the 34 buys: about $570 less loss (six 85 to 89 buys at 2%, BANC skipped, FCPT and PAM at 1.5%). Senior execs still get more than directors (+8) and officers (+10).
- Small sample and a falling market, so this is a trim, not a cut. Watch it next week.

Change 2 (reporting fix): the weekly tally now measures SPY from daily closes (last close before Monday to the latest close in the week) using the broker's daily bars, and labels the old run-time estimate as approx with the number of days it covers. Tests no longer overwrite WEEKLY.md and data/weekly when they run.

Not changed, and why:
- Minimum score, size table, stops, take profit, filters: no score band has 10 closed trades (65 to 74: 7, 75 to 84: 8, 85+: 5). The 8% stop fired 17 times in a market down about 10% since the first buy; tightening it was already tested on Nov 14 with no gain.
- Red-day brake, sector cap, money cap, cooldown: every one of them kept the network out of stocks that then fell.

Data notes:
- CRBG (bought Oct 29) is in positions_meta.json but not in the open positions and has no close in trades.jsonl. SEVN and CACC (from W45) still show as opened with no close. These three are left out of the per-dollar numbers.
- SCQCU split into SCQC and SCQCW after it was bought (before the SPAC filter existed). Still held, about $-14.

## 2026-11-20 (scheduler fix, no strategy or risk change)

Problem: this is a private repo, so every GitHub start is one short run. GitHub delivered the scheduled starts hours late: the first run of the day came at 20:53 UTC on Nov 18 (3:53 PM ET), 20:57 on Nov 19 and 20:42 on Nov 20, with the close at 21:00 UTC. Nothing fired in the morning, the old backup crons (12:41 to 18:31 UTC) did not arrive on time, and Nov 16 and 17 had no trade runs during hours either.
- Buys on Nov 18 to 20 were also blocked by the rules (money cap, sector cap, red-day brake at SPY -1.96% and -3.57%), so zero buys. Losses came from stops on existing positions. Equity $100,192 (Nov 13) to $96,935 (Nov 20).
Change (scheduling only): 14 start times now sit inside market hours on off minutes (13:37, 14:09, 14:34 ... 20:26 UTC, never more than 33 minutes apart from 14:34 on), covering both winter and summer hours. A daytime scheduled start that finds the market closed exits immediately. The 23:17 evening run, push kick and manual dispatch are unchanged. New test tests/test_schedule.py checks the coverage. Paper endpoint, 8% stop, 25 positions, 6 buys a day, 3% daily halt, red-day brake, sector cap 2, 1.5% entry cap and the $40,000 cap are untouched.

## 2026-11-14, later the same day (Doug's request: full trade review and a $40,000 money cap)

Change: new rule max_invested_dollars = $40,000. A buy that would push the money in stocks (held plus buys still waiting to fill) past $40,000 is skipped and logged as "money cap". This only tightens the rules; no limit was loosened.
- About $51,000 is in stocks today across 24 positions, so no new buys happen until stops, targets or time exits bring it under $40,000. Nothing is force sold.
- Blocked buys are now written once per day per stock and rule, so the cap does not flood blocks.jsonl. Three new tests.

Review of all 35 filled buys (public daily prices through Nov 13):
- Total result +$592 on $72,896 bought. Money tied up averaged about $31,000 a day, so about 0.75% a week on the money in stocks. Week W46 alone was about 1.8%, in a week the S&P 500 closed up about 2.6% (the tally's +1.53% is measured at run times, not at the close).
- Take profits: all 3 (ENPH, SRRK, ETRA) fell after the sale (now -24%, -16%, -2% from the exit). The 20% target earned its keep. Replayed with no cap or a 30% cap the book makes about $0 instead of +$604.
- Stop losses: of 8, two bounced after the stop (ASPE +12%, MSM +6%), two kept falling (TTMI -10%, DINO -3%), four are flat. Stops at 5% or 6% replay about the same as 8% (+$695, +$719).
- By score: 65 to 74 lost $157 on 14 buys (-0.8%), 75 to 84 made $599 on 10 (+3.0%), 85+ made $151 on 11 (+0.5%).
- Seven positions were up 9% to 19% at their peak and gave most of it back while waiting for 20%.

Two ideas proposed to Doug, NOT applied (13 trading days, replayed on the same trades that suggested them):
1. Buy only scores of 75+. Replay: +$716 with about $18,000 tied up instead of $31,000, about 1.5% a week on the money in stocks.
2. Sell any stock still under +2% after 5 trading days. Replay: +$848 instead of +$604, about 1.3% a week. Both together: about 1.8% a week.

## 2026-11-14 (week 2026-W46, Nov 9 to Nov 13)

**One fix, no strategy changes.**

The numbers:
- Week P&L $+908.59 vs a $500 target (5 trading days), about $182 a day vs $100. Since start $+192.05 over 13 days vs $1,300.
- Account +0.92% for the week vs S&P 500 (SPY) about +1.53%. A rising market carried most of the week; the network trailed it by about 0.6 points.
- Closed 5 this week (2 wins, 3 losses, 40%). Lifetime closed 11 (3 wins, 8 losses, 27%). Average win $+357.50 vs average loss $-167.25, so wins are about 2.1 times losses and the break-even win rate is about 32%.
- Exits this week: 2 take profits (SRRK $+285.26, ETRA $+385.44), 3 stop losses (API $-123.90, BANC $-119.33, AN $-251.45).
- Blocks: cooldown 2 (both ASPE on Nov 10, one stock), sector cap 1 (EGBN Nov 13, already 3 banks held). Red-day brake did not fire (SPY never fell 1% on a day). Public price data was not reachable from the review, so whether those blocks helped is not checked.

Change 1 (bug fix, makes an existing rule work as written): the 7-day re-buy cooldown now also counts losing closes from the same run.
- On Nov 13 AN hit its stop for $-251.45 and the same run bought 16 AN straight back at $177.50 (score 90, a new filing by the same CFO). The close was only written to trades.jsonl after the buy step had already read it, so the cooldown never saw it.
- trader.enter() now takes the run's exit events (just_closed) and adds any losing close to the cooldown list. run_network passes them in. Two new tests cover this.
- The AN position bought on Nov 13 is left alone; its normal stop and target still apply.

Why nothing else changed:
- 11 closed trades in total. No score band, insider type or sector has 10 or more closed trades. Directors are now 2 of 5 ($+213) and senior execs 1 of 5 ($-331), a reversal from last week, which shows how noisy these small slices are.
- 85+ band is 0 of 2 closed ($-489.61) but holds $+690.34 of open gains. Not enough to resize.

## 2026-11-07 (week 2026-W45, Nov 2 to Nov 6)

**No rule changes this week.**

The numbers:
- Week P&L $-564.00 vs a $500 target (5 trading days). Since start $-716.54 over 8 days vs $800.
- S&P 500 about -2.7% for the week (Thursday Nov 5 about -4.4%). Account -0.56%, so it held up about 2 points better than the market. The market explains the losing week.
- Closed 5 this week (1 win, 4 losses). Lifetime closed 6 (1 win, 5 losses). Average win $+401.80, average loss $-168.66.
- Exits: 5 stop losses, 1 take profit. Open positions: 25, open P&L $-247.19.

Why nothing changed:
- Only 6 closed trades in total. No slice (score band, insider type, sector) has 10 or more closed trades, so none of them is evidence yet.
- Directors are 0 for 3 closed ($-457.54) and the 65-74 band is 0 for 2 ($-274.34). Worth watching, not enough to cut.
- The red-day brake, sector cap and block logging went live Friday Nov 6 after the last buys, so there are no logged blocks to judge. Looking back: on Nov 5 (S&P about -4.4%) the network bought AN, INTC, PRLB, PAM and TBBK (CACC did not fill). The brake would have stopped them. Their open P&L is about $-152 combined, so it would have helped a little.
- Sector cap note: the book already holds 4 real estate and REIT names and 5 banks from before the cap existed. The cap blocks new buys in those sectors until they drop to 2 or fewer.

Data notes:
- SEVN (Nov 4) and CACC (Nov 5) show as opened but never closed. Both are absent from positions, most likely limit entries cancelled unfilled before cancel logging was added on Nov 6.
- SPY daily moves were not recorded this week (market.json started Nov 6), so the weekly file shows SPY as n/a. It should fill in next week.
