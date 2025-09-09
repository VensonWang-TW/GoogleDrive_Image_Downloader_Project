#發布的指令 .venv/bin/pyinstaller GoogleDriveImageCopy.spec
from __future__ import print_function
import os
import io
import google.auth
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
import tkinter as tk
from tkinter import filedialog

# 如果修改了这些范围，请删除文件 token.json
SCOPES = ['https://www.googleapis.com/auth/drive.readonly']

def select_json_file():
    """Open a file dialog to select the JSON file."""
    root = tk.Tk()
    root.withdraw()  # 隐藏主窗口
    root.attributes('-topmost', True)  # 設置視窗最上層
    json_file_path = filedialog.askopenfilename(
        title="Select JSON File",
        filetypes=[("JSON files", "*.json")]
    )
    root.destroy()  # 关闭 tkinter 窗口
    return json_file_path

def select_save_directory():
    """Open a file dialog to select the save directory."""
    root = tk.Tk()
    root.withdraw()  # 隐藏主窗口
    root.attributes('-topmost', True)  # 設置視窗最上層
    save_directory = filedialog.askdirectory(title="選擇儲存資料夾")
    root.destroy()  # 关闭 tkinter 窗口
    return save_directory

def authenticate():
    """Authenticate and return the Google Drive service."""
    creds = None
    use_existing_token = input("是否繼續使用上一次的 token.json? (y/n): ").strip().lower()

    if use_existing_token == 'y' and os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    
    if not creds or not creds.valid:
        json_file_path = select_json_file()  # 选择 JSON 文件

        if not json_file_path:  # 检查用户是否选择了文件
            print("No JSON file selected. Exiting.")
            return None

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(json_file_path, SCOPES)
            creds = flow.run_local_server(port=0)
        
        # 保存凭据
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    
    service = build('drive', 'v3', credentials=creds)
    return service

def search_files_in_folder(service, folder_id, file_name_part):
    """Search for files in a specific folder and its subfolders."""
    query = f"'{folder_id}' in parents"  # 查询指定文件夹中的文件
    #results = service.files().list(q=query, fields="files(id, name, mimeType)").execute()
    results = service.files().list(
        q=query,
        fields="files(id, name, mimeType)",
        supportsAllDrives=True,
        includeItemsFromAllDrives=True
    ).execute()
    items = results.get('files', [])

    for item in items:
        # 如果是文件，检查文件名
        if item['mimeType'] != 'application/vnd.google-apps.folder':
            if file_name_part in item['name']:
                yield item  # 返回符合条件的文件
        else:
            # 如果是文件夹，递归搜索 
            yield from search_files_in_folder(service, item['id'], file_name_part)

def save_file(file_handle, file_name, save_directory):
    """Save the downloaded file, handling name conflicts."""
    full_path = os.path.join(save_directory, file_name)  # 组合保存路径
    if os.path.exists(full_path):
        # 提示用户选择
        response = input(f"{full_path} already exists. Choose an option:\n1. Overwrite\n2. Skip\n3. Save as new file\nEnter your choice (1/2/3): ").strip()
        
        if response == '1':
            # 选择覆盖
            print(f"Overwriting {full_path}.")
        elif response == '2':
            # 选择跳过
            print("File not saved.")
            return
        elif response == '3':
            # 选择保存为新文件
            base_name, extension = os.path.splitext(file_name)
            counter = 1
            new_file_name = f"{base_name}_{counter}{extension}"
            while os.path.exists(os.path.join(save_directory, new_file_name)):
                counter += 1
                new_file_name = f"{base_name}_{counter}{extension}"
            full_path = os.path.join(save_directory, new_file_name)
            print(f"Saving as new file: {full_path}")
        else:
            print("Invalid choice. File not saved.")
            return

    with open(full_path, 'wb') as f:
        f.write(file_handle.read())
        print(f"Downloaded: {full_path}")

def search_and_download_file(service, file_name_part, folder_id=None, save_directory=None, exclude_list=None):
    """Search for a file by partial name and download it."""
    if folder_id:
        # 从指定文件夹及其子文件夹中搜索文件
        items = search_files_in_folder(service, folder_id, file_name_part)
    else:
        # 在所有文件中搜索
        #query = f"title contains '{file_name_part}'"  # 使用 contains 进行模糊搜索
        #results = service.files().list(q=query, fields="files(id, name, mimeType)").execute()
        results = service.files().list(
            q=f"name contains '{file_name_part}'",
            fields="files(id, name, mimeType)",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True
        ).execute()
        items = results.get('files', [])

    if not items:
        print('No files found.')
    else:
        # 让用户选择下载类型，只需输入一次
        download_type = input("Enter download type (psd, png, jpg, image, img): ").strip().lower()

        for item in items:
            # 进一步过滤文件名，排除包含特定字串的文件
            if any(exclude in item['name'] for exclude in (exclude_list or [])):
                print(f"Skipping {item['name']} due to exclusion criteria.")
                continue

            print(f"Found file: {item['name']} (ID: {item['id']}, MIME Type: {item['mimeType']})")

            # 进一步过滤文件名
            if file_name_part in item['name']:
                request = None

                if download_type == 'png' and item['mimeType'] == 'image/png':
                    request = service.files().get_media(fileId=item['id'])
                elif download_type == 'psd' and item['mimeType'] == 'image/x-photoshop':  # 假设 PSD 文件的 MIME 类型
                    request = service.files().get_media(fileId=item['id'])
                elif download_type == 'psd' and item['mimeType'] == 'image/vnd.adobe.photoshop':  # 假设 PSD 文件的 MIME 类型
                    request = service.files().get_media(fileId=item['id'])
                elif download_type == 'jpg' and item['mimeType'] == 'image/jpeg':  # 添加对JPEG文件的支持
                    request = service.files().get_media(fileId=item['id'])
                elif download_type in ['image', 'img'] and item['mimeType'].startswith('image/'):
                    request = service.files().get_media(fileId=item['id'])
                else:
                    print(f"Cannot download {item['name']} as {download_type}. Skipping...")
                    continue

                fh = io.BytesIO()
                try:
                    downloader = MediaIoBaseDownload(fh, request)
                    done = False
                    while done is False:
                        status, done = downloader.next_chunk()
                        print(f"Download {int(status.progress() * 100)}%.")
                    fh.seek(0)

                    # 保存文件
                    save_file(fh, item['name'], save_directory)  # 传递保存路径
                except Exception as e:
                    print(f"An error occurred while downloading {item['name']}: {e}")

if __name__ == '__main__':
    service = authenticate()
    if service:  # 确保身份验证成功
        file_name_part = input("請輸入圖案尺寸_語系，不要輸入完整尺寸，會搜尋不到 ex:500_en: ")  # 修改提示信息
        exclude_string = input("請輸入要排除的字串（可選，使用逗號分隔）: ").strip()  # 获取排除字串
        exclude_list = [s.strip() for s in exclude_string.split(',')] if exclude_string else []  # 生成排除字串列表
        folder_id = input("輸入Google Drive資料夾ID: ").strip()  # 获取文件夹 ID
        print("請選擇儲存資料夾")
        save_directory = select_save_directory()  # 选择保存路径
        search_and_download_file(service, file_name_part, folder_id if folder_id else None, save_directory, exclude_list)