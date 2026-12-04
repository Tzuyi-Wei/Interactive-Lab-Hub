# Flori 情緒音樂候選包

**目前狀態：已整理 20 首候選歌曲與四個資料夾，但此環境無法解析音樂網站網域，因此目前沒有 MP3 音檔下載成功。這不是已完成的音樂音檔包。**

## 下載方法

Mac：雙擊 `Download_Music.command`。若系統不允許執行，開啟 Terminal，貼上：

```sh
python3 /Users/alison/Downloads/Flori_Music/download_music.py
```

需 Python 3 和網路，不需額外套件。程式嘗試官方 MP3 來源及 Wikimedia 的同名存檔；下載後檢查基本 MP3 標頭與大小。尚未在可連外的環境完成端到端測試，因此網址變動仍可能造成失敗。失敗項目請依 `tracklist.csv` 的官方來源頁手動下載。成功的檔案會保留，重跑會略過。

## 四個分類

- `01_happy_開心`：延續明亮、愉快的感覺。
- `02_sad_難過`：溫暖陪伴，最後可轉向有希望的音色。
- `03_angry_生氣`：降低刺激、提供緩慢與寬闊的空間感。
- `04_bored_無聊`：輕快、好奇、有節奏但不猛烈。

分類代表「使用者的輸入情緒」，不是歌曲本身都表現那種情緒。

選曲依官方曲目介紹與 mood tags；尚未實際試聽，適合作為第一輪候選，沒有宣稱療效。展出前請逐首試聽，調整音量，尤其檢查 Floating Cities 是否太陰鬱、Lobby Time 是否太像電梯配樂。Almost in F、Light Awash、Relaxing Piano Music 是長篇曲目，下載量較大。

## 授權與署名

20 首皆為 Kevin MacLeod 的作品；目前官方頁面列 CC BY 4.0，免費使用需署名。來源：https://incompetech.com/music/royalty-free/licenses/

`CREDITS.txt` 提供逐首署名。請在裝置說明、專案文件及公開影片適當位置提供音樂署名和授權連結；後續剪輯、淡入淡出、循環或音量處理請註明變更。

## TouchDesigner 接入

`playlist.json` 含 emotion、relative_path、source_page 等欄位。音檔下載成功後，可依 happy / sad / angry / bored 篩選，再把選中檔案路徑交給 Audio File In CHOP。尚未下載的路徑不可直接播放。
