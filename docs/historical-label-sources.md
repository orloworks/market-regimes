# Sources for the historical regime audit

**The sources support selected historical events. Daily accuracy and severity across all seven regimes remain unverified.** The [episode tests](../tests/convergence.test.ts#L94-L174) check for an active day by a deadline and sometimes require minimum coverage. A flag already active on day one counts. The tests skip target severities and leave the overall false positive rate unknown. The [historical audit](historical-labels.md) reports agreement with each window and the [strategy study](reaction-study.md) evaluates subsequent returns.

Version 8 [grades scores](../src/grade.ts#L4-L29) against up to 504 prior sessions, with cutoffs at the 60th, 75th and 90th percentiles and a crisis override. The [confirmation rules](../src/types.ts#L50-L58) require [consecutive readings](../src/confirmation.ts#L4-L21) at the same level to enter and consecutive off days to exit. These choices affect both boundaries.

## External stress and public discussion

The [Office of Financial Research](https://www.financialresearch.gov/financial-stress-index/) defines positive values as above-average financial stress. Its [original methodology](https://www.financialresearch.gov/working-papers/2017/10/25/the-ofr-financial-stability-index/) and [reference-rate update](https://www.financialresearch.gov/working-papers/2023/06/27/transition-alternative-reference-rates-in-ofr-financial-stress-index/) document the index construction. The comparison matches observation dates retrospectively. The OFR reports a two-business-day data lag. A [separate measure of newspaper attention](public-discourse.md) checks whether the names match coverage of particular topics. Neither series supplies a definitive seven-label classification.

## Volatile

In [*Understanding the VIX* (2009), pp. 102–104, Exhibit 2 and note 9](https://www.whaley.info/_files/ugd/1362e1_436ab1bb3c504593afa818c471e08668.pdf#page=5), Whaley reports four runs above **34.22** for **more than 20 consecutive days**. That threshold was the 95th percentile of his January 1986 to October 2008 series. His last run spans September 26 through the sample cutoff on October 31, 2008.

The [generator](../scripts/generate-episode-targets.ts#L213-L241) uses a project threshold of 30. An earlier description incorrectly attributed it to Whaley. Its [eight windows](../tests/testdata/targets/volatile-regime-dates.json) require VIX above 30 for at least 10 sessions and exclude starts in the first 504 observations. The first spans September 15, 2008 to May 18, 2009. Overlap tests whether [trailing 21-session SPY volatility](../src/detectors.ts#L201-L231), subject to a 20% annualized floor, flags periods of elevated option-implied volatility.

## Crisis

The NBER [dates broad economic contractions retrospectively](https://www.nber.org/research/business-cycle-dating). Its [chronology, final two rows](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) and [FAQ on duration](https://www.nber.org/research/business-cycle-dating/business-cycle-dating-procedure-frequently-asked-questions) count January 2008 through June 2009 and March through April 2020. The [targets](../tests/testdata/targets/crisis-regime-dates.json) include both peak months, December 2007 and February 2020, which the NBER assigns to expansion. The committee met November 28, 2008 and [announced the peak December 1](https://www.nber.org/news/business-cycle-dating-committee-announcement-december-1-2008). The [June 8, 2020 announcement](https://www.nber.org/news/business-cycle-dating-committee-announcement-june-8-2020) matches the target.

The [crisis rule](../src/detectors.ts#L81-L197) measures acute selling. The [recession tests](../tests/convergence.test.ts#L66-L170) look for the first day in each window when SPY is at least 15% below its trailing 252-session high. They measure both the 10-session entry deadline and 40% coverage from that day, falling back to the window start if needed. This reuses a detector input and can leave earlier recession days unscored.

The [January 3 to October 13, 2022 window](../scripts/generate-episode-targets.ts#L295-L311) is a project-selected bear market outside the NBER recession chronology. Only one active day within 30 sessions of the anchor is required. The [Fed’s 2022 rate table](https://www.federalreserve.gov/monetarypolicy/openmarket.htm) shows five increases totaling 300 basis points by October 13. The earlier description counted seven increases totaling 425 basis points through December.

## Inflationary

[FRED’s T10YIE notes](https://fred.stlouisfed.org/series/T10YIE) define a ten-year nominal Treasury yield spread over same-maturity TIPS. [Kim, Walsh and Wei (2019), §2, equation 4](https://www.federalreserve.gov/econres/notes/feds-notes/tips-from-tips-update-and-discussions-20190521.html) separate expected inflation, inflation risk compensation and a TIPS liquidity adjustment. The spread alone cannot identify realized consumer inflation.

The [generator](../scripts/generate-episode-targets.ts#L81-L165) drops missing values. Its [2006 and 2022 windows](../tests/testdata/targets/inflationary-regime-dates.json) require more than 2.5% for at least 65 consecutive available observations. The 2022 window ends June 22. [BLS Table A](https://www.bls.gov/news.release/archives/cpi_09132022.htm) still shows 8.3% year-over-year CPI inflation in August.

The [detector](../src/detectors.ts#L392-L476) requires a 63-session TIP/TLT price ratio gain above 2% plus either TLT weakness or gains in both DBC and GLD. The [test](../tests/convergence.test.ts#L107-L109) checks this momentum signal against elevated breakeven levels.

## Quantitative easing

The [QE rule](../src/detectors.ts#L480-L570) uses market conditions and optional M2 growth. The [four hardcoded windows](../tests/testdata/targets/qe-regime-dates.json) allow 90 sessions to find one active day. This checks for favorable market conditions around policy events and cannot establish purchase dates or causality.

| Project window | Federal Reserve record |
|---|---|
| June 1, 2009 to August 31, 2010 | The [November 25, 2008 announcement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20081125b.htm) predates the [chosen response window](../scripts/generate-episode-targets.ts#L316-L323). June 1 is only 12 weeks after March 9, too soon for 63 post-trough sessions. [Mortgage purchases ended March 31, 2010](https://www.federalreserve.gov/monetarypolicy/clbs_SOMA_201007.htm) and [settlement was complete by August 19](https://www.federalreserve.gov/monetarypolicy/clbs_soma_201102.htm). |
| November 3, 2010 to June 30, 2011 | The start matches the [announcement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20101103a.htm). The [New York Fed’s program details](https://www.newyorkfed.org/markets/fast_facts_lsap.html) date purchases from November 12 through June 30. |
| September 13, 2012 to October 29, 2014 | [September’s decision](https://www.federalreserve.gov/newsevents/pressreleases/monetary20120913a.htm) added $40 billion a month in mortgage purchases. Its $85 billion figure included maturity extension. [Net Treasury purchases of $45 billion a month began in January 2013](https://www.federalreserve.gov/monetarypolicy/bst_openmarketops.htm). The [October 29 directive](https://www.newyorkfed.org/markets/opolicy/operating_policy_141029a.html) specified completion by month-end and leaves the final trade date unspecified. |
| March 23, 2020 to March 16, 2022 | The Fed [announced purchases March 15](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200315a.htm) and [made amounts open-ended March 23](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200323b.htm). [Net purchases ceased in early March 2022](https://www.federalreserve.gov/monetarypolicy/May-2022-Federal-Reserve-Balance-Sheet-Developments.htm), before the [March 16 rate increase decision](https://www.federalreserve.gov/newsevents/pressreleases/monetary20220316a.htm). |

## Remaining labels

The [choppy list](../tests/testdata/targets/choppy-regime-dates.json) is empty. The [target directory](../tests/testdata/targets) has no `trendDrawdown` or `newsDriven` windows. [Selected drawdown checks](../tests/convergence.test.ts#L200-L250) cover specific selloffs. The [news rule](../src/detectors.ts#L585-L681) counts gaps and outliers without identifying their cause. None of these three has an independent daily reference series in this suite.
