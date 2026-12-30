###########################################################
# File: label_handling.py
# Description: This is an auxiliary RLR file that defines 
#    methods which compare and manipulate labeling results.
# Author(s): Elan Segarra
###########################################################

import pandas as pd
import numpy as np
import warnings
from pathlib import Path

def transfer_labels(from_df, to_df, id_col1, id_col2, cols_to_transfer = None):
    """ Transfers the label results from one set of linkages to another set of linkages.
    
        Args:
            from_df (str or DataFrame): The path/DF that label results will be copied from.
            to_df (str or DataFrame): The path/DF that label results will be copied to.
            id_col1 (str): Identifies the column containing the IDs for the left dataframe.
            id_col2 (str): Identifies the column containing the IDs for the right dataframe.
            cols_to_transfer (list of str): Identifies the columns that will be transferred. 
                Default is the standard RLR label columns = ['rlr_l_id_exists','rlr_r_id_exists',
                'rlr_label_ind','rlr_label','rlr_modified','rlr_note']
    """
    if isinstance(from_df, str):             from_df = get_label_file(from_df)
    elif isinstance(from_df, pd.DataFrame):  from_df = from_df.copy()
    else:                                    raise ValueError(f"Unrecognized object for 'from_df', shold be a string path or a DataFrame")

    if isinstance(to_df, str):             to_df = get_label_file(to_df)
    elif isinstance(to_df, pd.DataFrame):  to_df = to_df.copy()
    else:                                    raise ValueError(f"Unrecognized object for 'to_df', shold be a string path or a DataFrame")

    if cols_to_transfer is None:
       cols_to_transfer = ['rlr_l_id_exists','rlr_r_id_exists', 'rlr_label_ind',
                              'rlr_label','rlr_modified','rlr_note']

    # Subset to just the columns of interest in the from_df
    from_df = from_df[[id_col1, id_col2]+cols_to_transfer].copy()
    # Check for any of these columns existing in to_df and warn they will be overwritten
    overwritten_cols = list(set(cols_to_transfer) & set(to_df.columns))
    if len(overwritten_cols) > 0:
        warnings.warn(f"This transfer will overwrite the values in the following columns: {overwritten_cols}")
        to_df.drop(columns=overwritten_cols,inplace=True)
    
    # Merge the datasets
    to_df = to_df.merge(from_df, how='left', on=[id_col1, id_col2], suffixes=('_to', '_from'))
    
    return to_df

def get_label_file(file_path, **kwargs):
    """
        Opens and returns the specified label file.
    """
    ext = Path(file_path).suffix.lower()
    
    if ext == '.csv':
        return pd.read_csv(file_path, **kwargs)
    elif ext in {'.xls', '.xlsx', '.xlsm', '.xlsb'}:
        return pd.read_excel(file_path, **kwargs)
    elif ext == '.dta':
        return pd.read_stata(file_path, **kwargs)
    else:
        raise ValueError(f"Unsupported file extension: '{ext}'")

def compare_labels(label_df1, label_df2, id_col1, id_col2, label_col='rlr_label',
                   print_results=False):
    """ Compares the labels found in the passed sets of labeled pairs

    Args:
        label_df1 (pd.DataFrame): The first group of labeled pairs
        label_df2 (pd.DataFrame): The second group of labeled pairs
        id_col1 (str): Identifies the column containing the IDs for the left dataframe.
        id_col2 (str): Identifies the column containing the IDs for the right dataframe.
        label_col (str, optional): Identifies the column with the labels. Defaults to 'rlr_label'.
    """
    df1 = label_df1[[id_col1, id_col2, label_col]].copy()
    df2 = label_df2[[id_col1, id_col2, label_col]].copy()

    # Merge on the ID columns and fill in labels for those not in either dataset
    df = pd.merge(df1, df2, how='outer', on=[id_col1, id_col2], indicator=True, suffixes=("_1","_2"))
    df.loc[df._merge=="left_only", label_col+"_2"] = "Pair Not Found"
    df.loc[df._merge=="right_only", label_col+"_1"] = "Pair Not Found"

    res = pd.crosstab(df[label_col+"_1"], df[label_col+"_2"], dropna=False, margins=True)

    if print_results:
        print(res)
    return res


def compare_matches(pairs1, pairs2, id_col1, id_col2, print_results=False):
    """Compare two DataFrames of unique ID pairs."""

    s1 = set(pairs1[[id_col1, id_col2]].itertuples(index=False, name=None))
    s2 = set(pairs2[[id_col1, id_col2]].itertuples(index=False, name=None))

    common = s1 & s2
    only1, only2 = s1 - s2, s2 - s1

    ids1_1, ids1_2 = set(pairs1[id_col1]), set(pairs2[id_col1])
    ids2_1, ids2_2 = set(pairs1[id_col2]), set(pairs2[id_col2])

    def classify(diff, other_id_col1, other_id_col2):
        return {
            "id_col1_absent": sum(a not in other_id_col1 for a, b in diff),
            "id_col2_absent": sum(b not in other_id_col2 for a, b in diff),
            "both_ids_present": sum(
                a in other_id_col1 and b in other_id_col2 for a, b in diff
            ),
        }

    d1 = classify(only1, ids1_2, ids2_2)
    d2 = classify(only2, ids1_1, ids2_1)

    stats = {
        "n_pairs1": len(s1),
        "n_pairs2": len(s2),
        "n_common": len(common),
        "n_only_pairs1": len(only1),
        "n_only_pairs2": len(only2),
        "pct_pairs1_in_pairs2": len(common) / len(s1) if s1 else None,
        "pct_pairs2_in_pairs1": len(common) / len(s2) if s2 else None,
        "pairs1_only_diagnostics": d1,
        "pairs2_only_diagnostics": d2,
    }

    if print_results:
        print(f"Pairs:        {len(s1):,} / {len(s2):,}")
        print(f"Common:       {len(common):,}")
        print(f"Only 1 / 2:   {len(only1):,} / {len(only2):,}")
        print(f"% in other:   {stats['pct_pairs1_in_pairs2']:.1%} / "
            f"{stats['pct_pairs2_in_pairs1']:.1%}")

        print("\nUnmatched pairs             Pairs1    Pairs2")
        print(f"{id_col1} absent              {d1['id_col1_absent']:>7,}   {d2['id_col1_absent']:>7,}")
        print(f"{id_col2} absent               {d1['id_col2_absent']:>7,}   {d2['id_col2_absent']:>7,}")
        print(f"Both IDs present            {d1['both_ids_present']:>7,}   "
            f"{d2['both_ids_present']:>7,}")

    return stats