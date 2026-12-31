# AssetGuard Development Workflow

This guide outlines the standard workflow for making changes to the AssetGuard codebase, testing those changes locally using the all-in-one Docker container, and deploying the updates to Docker Hub.

---

## The Containerized Workflow

To ensure that what you test locally is exactly what runs in production, you should use the Docker container to test your changes instead of running a local development server.

### Step 1: Edit the Code
Make your necessary changes to the Python files, HTML templates, or configuration files in your local text editor or IDE (like VSCode).

### Step 2: Build the Image Locally
Once you've made changes, you need to bake those changes into a new Docker image. Run the following command in the root of the project directory:

```bash
docker build -f infra/docker/Dockerfile -t boniyeamin/assetguard:latest .
```
*(This tells Docker to look at the current directory `.` and build the `assetguard` image using the instructions in `infra/docker/Dockerfile`.)*

### Step 3: Run the Container Locally (Test)
After the build is complete, stop any existing containers and run your newly built image to test your code:

```bash
# 1. Stop and remove the old container if it is running
docker rm -f assetguard

# 2. Run the new container on port 8001
docker run -d -p 8001:8001 --name assetguard -v assetguard-db:/var/lib/postgresql/data -v assetguard-data:/data boniyeamin/assetguard:latest
```

Wait about 10-15 seconds for PostgreSQL to initialize and Django to run its migrations. 

### Step 4: Check for Problems and Fix
Open your browser and navigate to `http://localhost:8001`. 
- **Verify** that your new features or bug fixes are working correctly.
- **Check Logs:** If something is broken (e.g., you get a 500 Server Error), check the container logs to see the Python traceback:
  ```bash
  docker logs assetguard
  ```
- **Iterate:** If you find a problem, go back to **Step 1**, edit the code to fix the issue, and repeat the build and run process.

### Step 5: Push to Docker Hub
Once you are 100% satisfied that your code is working perfectly inside the local container, it's time to release it to the world.

Make sure you are logged into Docker Hub:
```bash
docker login
```

Push the image to your repository:
```bash
docker push boniyeamin/assetguard:latest
```
*(Once pushed, any production server can pull this latest version!)*

### Step 6: Commit to Git (Version Control)
Finally, don't forget to save your raw code changes to GitHub:

```bash
git add .
git commit -m "Describe what features or fixes you made"
git push
```

---

## Summary Cheat Sheet

Here is the exact sequence of commands for the full lifecycle:

```bash
# 1. Make code edits...

# 2. Build and Test
docker build -f infra/docker/Dockerfile -t boniyeamin/assetguard:latest .
docker rm -f assetguard
docker run -d -p 8001:8001 --name assetguard -v assetguard-db:/var/lib/postgresql/data -v assetguard-data:/data boniyeamin/assetguard:latest

# 3. Check http://localhost:8001 for issues...

# 4. Push to Production
docker push boniyeamin/assetguard:latest
git add .
git commit -m "Update applied"
git push
```
