
# Welcome to your CDK Python project!

This is a blank project for CDK development with Python.

The `cdk.json` file tells the CDK Toolkit how to execute your app.

This project is set up like a standard Python project.  The initialization
process also creates a virtualenv within this project, stored under the `.venv`
directory.  To create the virtualenv it assumes that there is a `python3`
(or `python` for Windows) executable in your path with access to the `venv`
package. If for any reason the automatic creation of the virtualenv fails,
you can create the virtualenv manually.

To manually create a virtualenv on MacOS and Linux:

```
$ python3 -m venv .venv
```

After the init process completes and the virtualenv is created, you can use the following
step to activate your virtualenv.

```
$ source .venv/bin/activate
```

If you are a Windows platform, you would activate the virtualenv like this:

```
% .venv\Scripts\activate.bat
```

Once the virtualenv is activated, you can install the required dependencies.

```
$ pip install -r requirements.txt
```

## 2. Install Layers

REMEMBER THAT LAYER FOR LAMBDA IS DIFFERENT FROM LAYER IN REQUIREMENTS-DEV.
LAMBDA NEEDS ADDITIONAL LIBRARIES FOR PSYCOPG2 TO RUN THEREFORE A SPECIAL
LAYER aws-psycopg2 IS CREATED. ON THE LOCAL WE NEED TO INSTALL psycopg2-binary

```
pip3 install aws-psycopg2 --target src-backend-app/_layers/pglib/python/lib/python3.11/site-packages
```

```
pgvector layer is installed using a Docker Container on AWS Cloud 9. It doesnt work anywhere else
```



```
pip3 install geopy --target src-backend-app/_layers/geopy/python/lib/python3.11/site-packages
```

```
pip3 install GeoAlchemy2 --target src-backend-app/_layers/pglib/python/lib/python3.11/site-packages
```

```
pip3 install geoserver-restconfig --target src-backend-app/_layers/geopy/python/lib/python3.11/site-packages
```

##### NLTK WAS INSTALLED USING PYTHON 3.11 INSTALLED ON AMAZON LINUX EC2 MACHINE

### Inside VSCode

We can use the `env` option in VSCode's launch configuration like below.

```
        {
            "name": "Debug Current Python File",
            "type": "debugpy",
            "request": "launch",
            "program": "${file}",
            "console": "integratedTerminal",
            "env": {
                "PYTHONPATH": "D:/workspace/kitsa/backend/src-backend-app/_layers/util_pg/python",
            }
        }
```


## 3. DEPLOY STACKS

DEPLOY BACKEND STACK IN DEV OR PRD

```
cdk deploy -c stage=dev --all
```

```
cdk deploy -c stage=stg --all
```

```
cdk deploy -c stage=prd --all
```

```
cdk deploy -c stage=web --all
```

```
cdk deploy -c stage=operations --all
```