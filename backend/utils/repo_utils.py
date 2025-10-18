
import re
import tempfile
from fastapi import HTTPException, UploadFile
from starlette import requests
from typing_extensions import Any, Dict, List, Optional, Tuple
import os
import tempfile
import shutil
import zipfile
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple
from fastapi import UploadFile, HTTPException
import requests
from urllib.parse import urlparse

def parse_repo_url(repo_url: str) -> Dict[str, str]:
      """Parse GitHub repository URL into owner, repo, and optional branch/path."""
      pattern = r"github.com[:/](?P<owner>[^/]+)/(?P<repo>[^/#]+)(?:/(tree|blob)/(?P<last_string>.+))?"
      m = re.search(pattern, repo_url)
      if not m:
          return {
              "owner": "unknown",
              "repo": "repository",
              "last_string": "",
          }  # Default for non-matching URLs
      return m.groupdict(default="")
      
async def _process_input(
      repo_url: Optional[str],
      branch: Optional[str],
      zip_file: Optional[UploadFile],
      access_token: Optional[str] = None,
  ) -> Tuple[List[Dict[str, Any]], str, List[str]]:
      temp_zip_file_path: Optional[str] = None
      created_dirs_for_rmtree: List[str] = []
      headers = {}

      try:
          # Create temp directory in project folder
          project_temp_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp")
          os.makedirs(project_temp_dir, exist_ok=True)

          # Create temporary zip file in project temp directory
          temp_zip_obj = tempfile.NamedTemporaryFile(delete=False, suffix=".zip", dir=project_temp_dir)
          temp_zip_file_path = temp_zip_obj.name
          print(f"📦 Zip file stored at: {temp_zip_file_path}")

          with temp_zip_obj:

              if repo_url:
                  parsed = urlparse(repo_url)
                  if "github.com" in parsed.netloc.lower():
                      # Normalize repo URL
                      path_parts = parsed.path.strip("/").split("/")
                      if len(path_parts) < 2:
                          raise HTTPException(
                              status_code=400,
                              detail="Invalid GitHub repo URL format. Expected 'https://github.com/owner/repo'.",
                          )

                      owner, repo = path_parts[:2]
                      safe_branch = branch or "main"

                      actual_zip_url = f"https://api.github.com/repos/{owner}/{repo}/zipball/{safe_branch}"

                      headers = {
                          "Accept": "application/vnd.github.v3+json",
                          "User-Agent": os.getenv("GITHUB_USER_AGENT", "fastapi-app")
                      }
                      if access_token:
                          headers["Authorization"] = f"Bearer {access_token}"
                  else:
                      # Direct ZIP link or unknown host
                      actual_zip_url = repo_url

                  # Download ZIP
                  r = requests.get(actual_zip_url, stream=True, timeout=60, headers=headers)
                  if r.status_code != 200:
                      raise HTTPException(
                          status_code=r.status_code,
                          detail=f"Failed to download ZIP. Status: {r.status_code} URL: {actual_zip_url}"
                      )
                  print(actual_zip_url)

                  for chunk in r.iter_content(chunk_size=8192):
                      temp_zip_obj.write(chunk)

              elif zip_file:
                  content = await zip_file.read()
                  temp_zip_obj.write(content)
                  await zip_file.close()

              else:
                  raise HTTPException(
                      status_code=400,
                      detail="Either 'repo_url' or 'zip_file' must be provided."
                  )

          # Extract
          extracted_files, temp_extract_dir_path = extract_zip_contents(temp_zip_file_path)
          created_dirs_for_rmtree.append(temp_extract_dir_path)
          print(f"📁 Files extracted to: {temp_extract_dir_path}")
          print(f"📊 Total files extracted: {len(extracted_files)}")

          return extracted_files, temp_extract_dir_path, created_dirs_for_rmtree

      except HTTPException:
          raise  # Pass through expected errors
      except Exception as e:
          raise HTTPException(
              status_code=500,
              detail=f"Error processing input: {str(e)}"
          )
          # finally:
          # if temp_zip_file_path and os.path.exists(temp_zip_file_path):
          #     os.unlink(temp_zip_file_path)
              
              
              
def extract_zip_contents(zip_file_path: str) -> tuple[List[Dict[str, Any]], str]:
    """Extract files from a ZIP archive and return file list with paths."""
    # Create extraction directory in project temp folder
    project_temp_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp")
    os.makedirs(project_temp_dir, exist_ok=True)
    temp_dir = tempfile.mkdtemp(dir=project_temp_dir)
    files = []
    try:
        with zipfile.ZipFile(zip_file_path, "r") as zip_ref:
            zip_ref.extractall(temp_dir)
            for root, _, filenames in os.walk(temp_dir):
                for fname in filenames:
                    full_path = os.path.join(root, fname)
                    # Ensure rel_path is POSIX-style for consistency
                    rel_path = Path(os.path.relpath(full_path, temp_dir)).as_posix()
                    files.append({"path": rel_path, "full_path": full_path})
    except zipfile.BadZipFile:
        shutil.rmtree(temp_dir)  # Clean up extraction dir if zip is bad
        raise HTTPException(status_code=400, detail="Invalid ZIP file.")
    except Exception as e:
        shutil.rmtree(temp_dir)  # Clean up extraction dir on other errors
        raise HTTPException(status_code=500, detail=f"Failed to extract ZIP: {str(e)}")
    return files, temp_dir

