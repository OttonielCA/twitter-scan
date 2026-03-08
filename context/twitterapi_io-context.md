# Get User Last Tweets

import requests

url = "https://api.twitterapi.io/twitter/user/last_tweets"

headers = {"X-API-Key": "<api-key>"}

response = requests.get(url, headers=headers)

print(response.text)

---

# Get My Account Info

import requests

url = "https://api.twitterapi.io/oapi/my/info"

headers = {"X-API-Key": "<api-key>"}

response = requests.get(url, headers=headers)

print(response.text)

---

# Get Trends

import requests

url = "https://api.twitterapi.io/twitter/trends"

headers = {"X-API-Key": "<api-key>"}

response = requests.get(url, headers=headers)

print(response.text)

---

# Add a twitter user to monitor his tweets

import requests

url = "https://api.twitterapi.io/oapi/x_user_stream/add_user_to_monitor_tweet"

payload = { "x_user_name": "<string>" }
headers = {
    "X-API-Key": "<api-key>",
    "Content-Type": "application/json"
}

response = requests.post(url, json=payload, headers=headers)

print(response.text)

---

# Remove a user from monitor list

import requests

url = "https://api.twitterapi.io/oapi/x_user_stream/remove_user_to_monitor_tweet"

payload = { "id_for_user": "<string>" }
headers = {
    "X-API-Key": "<api-key>",
    "Content-Type": "application/json"
}

response = requests.post(url, json=payload, headers=headers)

print(response.text)

---

# Get Users to Monitor Tweet

import requests

url = "https://api.twitterapi.io/oapi/x_user_stream/get_user_to_monitor_tweet"

headers = {"X-API-Key": "<api-key>"}

response = requests.get(url, headers=headers)

print(response.text)

---

# Get User Info
import requests

url = "https://api.twitterapi.io/twitter/user/info"

headers = {"X-API-Key": "new1_cdb320e04c8f4e9c9bf60336a47c9e70"}

response = requests.get(url, headers=headers)

print(response.text)