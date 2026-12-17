from locust import HttpUser, task, between
from bs4 import BeautifulSoup
from locust.exception import StopUser
from dotenv import load_dotenv
from pathlib import Path
import os
from gevent.lock import Semaphore
import csv
from collections import deque

with open("/home/user/eKYC_OCR/ekycapp/test_users.csv", encoding="utf-8") as f:
    users = deque(csv.DictReader(f))

load_dotenv() 
file_lock=Semaphore()
def get_csrf(html):
    soup=BeautifulSoup(html,"html.parser")
    token=soup.find("input",{"name":"csrf_token"})
    return token["value"] if token else None

class OCRUser(HttpUser):
    def on_start(self):
        if not users:
            raise StopUser()
        user=users.popleft()
        response=self.client.get("/login",name="GET/login")
        token=get_csrf(response.text)
        if not token:
            raise StopUser()
        self.client.post("/login",data={"username":user["username"],"password":user["password"],"csrf_token":token},allow_redirects=False)
        response=self.client.get("/ocr",name="GET/ocr")

        self.csrf_token=get_csrf(response.text)
        if not self.csrf_token:
            raise StopUser()

        with open("/home/user/eKYC_OCR/ekycapp/static/images/cccd_scan_1.jpeg", "rb") as f:
            with self.client.post(
                "/ocr", 
                files={
                    "combined_image": ("cccd_scan_1.jpeg", f, "image/jpeg")
                }, 
                data={
                    "uploadedMode": "combined",
                    "csrf_token": self.csrf_token
                },
                catch_response=True,
            ) as response:
                if response.status_code != 200:
                    response.failure(f"Failed to perform OCR: {response.status_code}")
                elif "/login" in response.url:
                    response.failure("Redirected to login page, session may have expired.")
                else:
                    response.success()
                path=Path("/home/user/eKYC_OCR/ekycapp/o_result.txt")
                with file_lock:
                    with open(path,"a",encoding="utf-8") as f:
                        f.write("\n===== OCR Result =====\n")
                        f.write(f"\n===== USER {user['username']} =====\n")
                        f.write(response.text)
    @task(2)
    def home(self):
        self.client.get("/")
    @task(1)
    def ocr_history(self):
        self.client.get("/ocr/history")

    
