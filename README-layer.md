# Make the UTIL ML Layer


```
cat << 'EOF' > Dockerfile
FROM public.ecr.aws/lambda/python:3.11

# Install required packages
RUN yum install -y zip gcc python3-devel postgresql-devel

# Set working directory
WORKDIR /var/task

# Create the directory structure
RUN mkdir -p util_ml/python

# Install all required packages
RUN pip install --upgrade pip && \
    pip install \
    openai \
    anthropic \
    --target util_ml/python/

# Create zip file
RUN cd util_ml/python && \
    zip -r9 ../../util_ml_layer.zip .

EOF
```

```
cat << 'EOF' > build.sh
#!/bin/bash

# Build the Docker image
docker build -t util_ml-layer .

# Create a container
docker create --name temp_container util_ml-layer

# Copy the zip file from the container
docker cp temp_container:/var/task/util_ml_layer.zip .

# Remove the container
docker rm temp_container

# List contents of zip to verify
echo "Contents of the layer:"
unzip -l util_ml_layer.zip | grep -E "util_ml|anthropic|openai"
EOF

chmod +x build.sh
./build.sh
```


# Make the Asyncpg Layer
```
cat << 'EOF' > Dockerfile
FROM public.ecr.aws/lambda/python:3.11

# Install required packages
RUN yum install -y zip gcc python3-devel postgresql-devel

# Set working directory
WORKDIR /var/task

# Create the directory structure
RUN mkdir -p python/lib/python3.11/site-packages

# Install all required packages
RUN pip install --upgrade pip && \
    pip install \
    asyncpg==0.28.0 \
    greenlet==2.0.2 \
    sqlalchemy[asyncio]==2.0.20 \
    --target python/lib/python3.11/site-packages/

# Create zip file
RUN cd python && \
    zip -r9 ../asyncpg_layer.zip .

EOF
```

```
cat << 'EOF' > build.sh
#!/bin/bash

# Build the Docker image
docker build -t asyncpg-layer .

# Create a container
docker create --name temp_container asyncpg-layer

# Copy the zip file from the container
docker cp temp_container:/var/task/asyncpg_layer.zip .

# Remove the container
docker rm temp_container

# List contents of zip to verify
echo "Contents of the layer:"
unzip -l asyncpg_layer.zip | grep -E "asyncpg|greenlet|sqlalchemy"

# Upload to Lambda
aws lambda publish-layer-version \
    --layer-name "asyncpg-layer" \
    --description "AsyncPG Layer with greenlet for Python 3.11" \
    --zip-file fileb://asyncpg_layer.zip \
    --compatible-runtimes "python3.11" \
    --compatible-architectures "x86_64"
EOF

chmod +x build.sh
./build.sh
```