import dropbox
from dropbox.exceptions import ApiError, AuthError
import os

class DropboxGateway:
    def __init__(self, refresh_token=None, app_key=None, app_secret=None):
        self.refresh_token = refresh_token or os.getenv("DROPBOX_REFRESH_TOKEN", "3m9GAmoolyQAAAAAAAAAAWzrhioxNmXRy2buBZdw6UTEVdpJ6soNIv1iBAfnsppj")
        self.app_key = app_key or os.getenv("DROPBOX_APP_KEY", "m7h8s73c0fgpkxs")
        self.app_secret = app_secret or os.getenv("DROPBOX_APP_SECRET", "rxy7lwul22i3k45")
        self.dbx = None

    def _connect(self):
        """Lazy connection to Dropbox using refresh token."""
        if self.dbx is None:
            try:
                self.dbx = dropbox.Dropbox(
                    oauth2_refresh_token=self.refresh_token,
                    app_key=self.app_key,
                    app_secret=self.app_secret
                )
            except Exception as e:
                print(f"Error connecting to Dropbox: {e}")
                return False
        return True

    def upload_file(self, local_path, dropbox_path):
        """
        Uploads a file to Dropbox.
        local_path: Path to the local file.
        dropbox_path: Destination path in Dropbox (e.g., '/Bulletins/Janvier/2024/file.pdf').
        """
        if not self._connect():
            return {"status": "error", "message": "Failed to connect to Dropbox"}

        try:
            with open(local_path, "rb") as f:
                # Use WriteMode.overwrite if you want to replace existing files
                self.dbx.files_upload(f.read(), dropbox_path, mode=dropbox.files.WriteMode.overwrite)
            return {"status": "success", "message": f"Uploaded to {dropbox_path}", "path": dropbox_path}
        except ApiError as err:
            print(f"Dropbox API error: {err}")
            return {"status": "error", "message": str(err)}
        except AuthError as err:
            print(f"Dropbox Auth error: {err}")
            return {"status": "error", "message": "Authentication failed"}
        except Exception as e:
            print(f"Error uploading to Dropbox: {e}")
            return {"status": "error", "message": str(e)}

    def upload_bytes(self, file_bytes, dropbox_path):
        """
        Uploads bytes directly to Dropbox.
        file_bytes: The bytes of the file.
        dropbox_path: Destination path in Dropbox.
        """
        if not self._connect():
            return {"status": "error", "message": "Failed to connect to Dropbox"}

        try:
            self.dbx.files_upload(file_bytes, dropbox_path, mode=dropbox.files.WriteMode.overwrite)
            return {"status": "success", "message": f"Uploaded to {dropbox_path}", "path": dropbox_path}
        except ApiError as err:
            print(f"Dropbox API error: {err}")
            return {"status": "error", "message": str(err)}
        except Exception as e:
            print(f"Error uploading bytes to Dropbox: {e}")
            return {"status": "error", "message": str(e)}

    def get_share_link(self, dropbox_path):
        """
        Creates a shared link for the file at dropbox_path.
        If a link already exists, returns it.
        """
        if not self._connect():
            return {"status": "error", "message": "Failed to connect to Dropbox"}

        try:
            # Check if a link already exists
            links = self.dbx.sharing_list_shared_links(path=dropbox_path, direct_only=True).links
            if links:
                url = links[0].url
            else:
                # Create a new link
                shared_link_metadata = self.dbx.sharing_create_shared_link_with_settings(dropbox_path)
                url = shared_link_metadata.url
            
            # Dropbox links usually end with ?dl=0 (for preview page). 
            # ?dl=1 is for forced download (BEST for opening in most PDF viewers/browsers).
            # Replace any existing parameters to be sure
            url = url.split('?')[0] + "?dl=1"
            
            return {"status": "success", "url": url}
        except ApiError as err:
            print(f"Dropbox API error (sharing): {err}")
            return {"status": "error", "message": str(err)}
        except Exception as e:
            print(f"Error getting share link: {e}")
            return {"status": "error", "message": str(e)}
