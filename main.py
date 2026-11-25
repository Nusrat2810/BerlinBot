
import os

# Use the project folder as the working directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
from core import methods as m1
from core import HelperTools as ht
from config import pdict


@ht.timer
def main():
    """Start the Berlin OSM application."""

    # Read population data
    df_residents = pd.read_csv(
        "datasets/" + pdict["file_residents"],
        sep=",",
        decimal="."
    )

    # Prepare population data
    df_residents = m1.preprop_resid(df_residents)

    # Start Streamlit application
    m1.make_streamlit_app(pdict, df_residents)


if __name__ == "__main__":
    main()
