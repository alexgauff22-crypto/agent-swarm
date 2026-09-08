import os
import zipfile
import tempfile
import subprocess
import logging

logger = logging.getLogger(__name__)

def deploy_bot(zip_path: str, bot_name: str) -> dict:
    tmp_dir = tempfile.mkdtemp(prefix="deploy_" + bot_name + "_")
    
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(tmp_dir)
    
    # Ищем папку внутри ZIP (может не совпадать с bot_name)
    bot_dir = os.path.join(tmp_dir, bot_name)
    if not os.path.exists(bot_dir):
        subdirs = [d for d in os.listdir(tmp_dir) if os.path.isdir(os.path.join(tmp_dir, d))]
        if subdirs:
            bot_dir = os.path.join(tmp_dir, subdirs[0])
        else:
            bot_dir = tmp_dir
    
    container_name = bot_name.replace("_", "-") + "-bot"
    image_name = container_name + ":latest"
    
    # Убиваем старый контейнер если есть
    subprocess.run(["docker", "rm", "-f", container_name],
                   capture_output=True)
    
    # Build
    logger.info(f"deployer: building {image_name}")
    build = subprocess.run(
        ["docker", "build", "-t", image_name, "."],
        cwd=bot_dir,
        capture_output=True, text=True
    )
    if build.returncode != 0:
        logger.error("deployer: build failed\n" + build.stderr)
        return {"ok": False, "error": build.stderr[-500:]}
    
    # Run
    logger.info(f"deployer: running {container_name}")
    run = subprocess.run(
        ["docker", "run", "-d", "--name", container_name,
         "--restart", "unless-stopped", image_name],
        capture_output=True, text=True
    )
    if run.returncode != 0:
        logger.error("deployer: run failed\n" + run.stderr)
        return {"ok": False, "error": run.stderr[-500:]}
    
    container_id = run.stdout.strip()[:12]
    logger.info(f"deployer: started {container_name} ({container_id})")
    return {"ok": True, "container": container_name, "id": container_id}
