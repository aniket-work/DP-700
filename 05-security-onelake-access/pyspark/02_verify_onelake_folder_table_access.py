"""Episode 05: Verify OneLake Folder & Table Access in lh_northwind_bronze (Fabric Notebook).

Run in a Microsoft Fabric PySpark notebook attached to lh_northwind_bronze inside test-lab.
When executed as a Workspace Admin/Member/Contributor, all tables and folders are readable
(because those workspace roles bypass OneLake security). When executed as a Viewer or item-Read
user assigned to StoreAnalystsRead, Tables/customers_pii and Files/hr_payroll raise AccessDenied.
"""

TARGET_TABLES = ["orders", "stores", "products", "customers_pii"]
TARGET_FOLDERS = [
    "Files/raw_orders",
    "Files/partner_feeds",
    "Files/hr_payroll",
]


def check_lakehouse_tables(spark_session):
    results = {}
    for tbl in TARGET_TABLES:
        try:
            cnt = spark_session.table(tbl).count()
            results[f"Tables/{tbl}"] = f"ALLOWED ({cnt} rows)"
        except Exception as exc:
            results[f"Tables/{tbl}"] = f"DENIED ({type(exc).__name__})"
    return results


def check_onelake_folders(mssparkutils_mod):
    results = {}
    for folder in TARGET_FOLDERS:
        try:
            entries = mssparkutils_mod.fs.ls(folder)
            results[folder] = f"ALLOWED ({len(entries)} entries)"
        except Exception as exc:
            results[folder] = f"DENIED ({type(exc).__name__})"
    return results


if __name__ == "__main__":
    print("Attach this script to a Fabric notebook on lh_northwind_bronze and call:")
    print("  check_lakehouse_tables(spark)")
    print("  check_onelake_folders(mssparkutils)")
