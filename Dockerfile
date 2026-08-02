# Use a slim official Python image
FROM python:3.12-slim

# Set the working directory inside the container
WORKDIR /app

# Install Python dependencies first so this layer is cached unless
# requirements.txt changes. This container runs against SQLite (see
# USE_SQLITE below), so mysqlclient - which needs MariaDB's dev headers
# to compile - is skipped; install it yourself if you switch this image
# to MariaDB.
COPY requirements.txt .
RUN grep -v '^mysqlclient' requirements.txt > requirements.docker.txt \
    && pip install --no-cache-dir -r requirements.docker.txt

# Copy the rest of the Django project into the container
COPY . .

# Run against SQLite by default so the image is self-contained and works
# without a separate MariaDB service (e.g. on Docker Playground)
ENV USE_SQLITE=1
EXPOSE 8000

# Apply migrations, seed the Reader/Editor/Journalist groups, then serve
CMD python manage.py migrate \
    && python manage.py create_groups \
    && python manage.py runserver 0.0.0.0:8000
