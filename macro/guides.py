"""The figures to record for each type of release, under their official names, and what the page says about them.

"what" is copied from the official source named beside it. The page doesn't explain why a figure matters,
because that would be an interpretation.
"""

GUIDES = {
    "cpi": {
        "name": "Consumer Price Index (CPI)",
        "figures": [
            "All items, 12-month change",
            "All items less food and energy, 12-month change",
            "All items, 1-month change, seasonally adjusted",
        ],
        "what": "“The Consumer Price Index (CPI) measures the change in prices paid by consumers for goods and services.”",
        "source": ["BLS", "https://www.bls.gov/news.release/cpi.htm"],
    },
    "pce": {
        "name": "PCE price index",
        "figures": [
            "PCE price index, change from one year ago",
            "PCE price index excluding food and energy, change from one year ago",
        ],
        "what": "“A measure of the prices that people living in the United States, or those buying on their behalf, "
        "pay for goods and services.”",
        "source": ["BEA", "https://www.bea.gov/data/personal-consumption-expenditures-price-index"],
    },
    "jobs": {
        "name": "The Employment Situation",
        "figures": ["Unemployment rate", "Total nonfarm payroll employment, 1-month change"],
        "what": "“The unemployment rate represents the number unemployed as a percent of the labor force.”",
        "source": ["BLS", "https://www.bls.gov/cps/lfcharacteristics.htm"],
    },
    "gdp": {
        "name": "GDP",
        "figures": ["Real GDP, percent change from the preceding quarter at an annual rate"],
        "what": "“The value of the final goods and services produced in the United States is the gross domestic product.” "
        "Real GDP has been “adjusted to remove the effects of inflation over time”.",
        "source": ["BEA", "https://www.bea.gov/resources/learning-center/what-to-know-gdp"],
    },
    "fed": {
        "name": "FOMC meeting",
        "figures": ["Target range for the federal funds rate, upper limit"],
        "what": "The federal funds rate is “the interest rate at which depository institutions lend reserve balances to "
        "other depository institutions overnight.” The FOMC sets a target range for it.",
        "source": ["Federal Reserve", "https://www.federalreserve.gov/monetarypolicy/openmarket.htm"],
    },
    "auction": {
        "name": "Treasury auction",
        "figures": ["High Yield, %", "Bid-to-Cover Ratio", "Offering Amount, $ billion"],
        "what": "Treasury notes “have maturities of at least one year, but of not more than ten years.” Treasury bonds "
        "“have maturities of more than ten years.”",
        "source": ["31 CFR Part 356", "https://www.ecfr.gov/current/title-31/subtitle-B/chapter-II/subchapter-A/part-356/subpart-A"],
    },
}
