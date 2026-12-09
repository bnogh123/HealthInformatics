# Run this file to make sure your configurations with MySQL and Azure Databricks are working!

import config
from load_to_mysql import make_engine
from databricks.sdk import WorkspaceClient

try:
    print(make_engine().connect().exec_driver_sql('SELECT VERSION()').scalar())
    print(WorkspaceClient().current_user.me().user_name)
    print("Connections Stable")
except Exception as e:
    raise e