import streamlit as st
import pandas as pd
import google.generativeai as genai
import cloudscraper
from bs4 import BeautifulSoup
import feedparser
import time
import random

st.set_page_config(page_title="Letterboxd AI: Top 10 Öneri", page_icon="💎", layout="centered")

API_KEY = st.secrets["GOOGLE_API_KEY"]

genai.configure(api_key=API_KEY)
model = genai.GenerativeModel('gemini-flash-latest')


def try_scrape_full(username):
    scraper = cloudscraper.create_scraper(browser={'browser': 'chrome', 'platform': 'windows', 'desktop': True})
    all_films = []

    for page_num in range(1, 4):
        url = f"https://letterboxd.com/{username}/films/page/{page_num}/"
        try:
            response = scraper.get(url)
            soup = BeautifulSoup(response.text, 'html.parser')

            if soup.title and ("Captcha" in soup.title.text or "Just a moment" in soup.title.text):
                return [], "BLOCKED"

            posters = soup.find_all('li', class_='poster-container')
            if not posters:
                break

            for poster in posters:
                try:
                    img = poster.find('img')
                    name = img['alt'] if img else "Bilinmiyor"

                    rating = 0
                    rating_span = poster.find('span', class_='rating')
                    if rating_span:
                        for c in rating_span.get('class', []):
                            if c.startswith('rated-'):
                                rating = int(c.split('-')[1]) / 2.0

                    all_films.append({'name': name, 'rating': rating})
                except:
                    continue

        except:
            break

    return all_films, "OK"


def scrape_rss_fallback(username):
    films = []

    rss_url = f"https://letterboxd.com/{username}/rss/"
    feed = feedparser.parse(rss_url)

    for entry in feed.entries:
        try:
            title = entry.get('letterboxd_filmtitle')
            rating = float(entry.get('letterboxd_memberrating', 0))
            if title:
                films.append({'name': title, 'rating': rating})
        except:
            continue

    try:
        scraper = cloudscraper.create_scraper()
        profile_url = f"https://letterboxd.com/{username}/"
        resp = scraper.get(profile_url)
        soup = BeautifulSoup(resp.text, 'html.parser')

        faves = soup.find('section', id='favourites')
        if faves:
            posters = faves.find_all('li', class_='poster-container')
            for poster in posters:
                img = poster.find('img')
                if img:
                    films.append({'name': img['alt'], 'rating': 5.0})
    except:
        pass

    return films


def get_ai_analysis(films, username, source_type):
    df = pd.DataFrame(films).drop_duplicates(subset=['name'])

    top = df[df['rating'] >= 4.0].head(10)
    bottom = df[df['rating'] <= 2.5].head(5)
    if bottom.empty:
        bottom_text = "Yok (Her şeyi beğenmiş veya sadece sevdiklerini eklemiş)"
    else:
        bottom_text = bottom[['name', 'rating']].to_string(index=False)

    prompt = f"""
    SEN ÇOK BİLGİLİ, HAFİF ALAYCI BİR SİNEFİL MENTORSUN.
    Kullanıcı: {username}
    Veri Kaynağı: {source_type}

    SEVDİĞİ FİLMLER:
    {top[['name', 'rating']].to_string(index=False)}

    SEVMEDİĞİ/DÜŞÜK PUANLI FİLMLER:
    {bottom_text}

    GÖREVİN:
    1.  **Karakter Analizi:** (2-3 cümleyle bu kişinin sinema zevkini analiz et).
    2.  **Red Flag:** (Zevkindeki en büyük tutarsızlık veya klişe nedir?).
    3.  **ÖZEL SEÇKİ (10 FİLM):** Bu kişiye özel, Letterboxd'da popüler olmayan (Hidden Gem), kıyıda köşede kalmış ama **tam onun zevkine uyacak 10 TANE film öner.**
       Listeyi madde madde yaz ve her filmin yanına neden önerdiğini 1 cümleyle ekle.
    """
    return model.generate_content(prompt).text


st.title("💎 Letterboxd: Top 10 Küratör")
st.info("Bu modül, profilini analiz edip sana özel 10 'Hidden Gem' film önerir.")

with st.form("form"):
    user = st.text_input("Kullanıcı Adı:", placeholder="nsqo")
    btn = st.form_submit_button("10 Film Öner ")

if btn and user:
    status = st.empty()
    status.text(" Veriler toplanıyor...")

    films, msg = try_scrape_full(user)
    source = "Tam Profil Taraması"

    if not films or msg == "BLOCKED":
        status.warning("⚠ Güvenlik Duvarı aşılamadı, B Planı (RSS) devreye giriyor...")
        time.sleep(1)
        films = scrape_rss_fallback(user)
        source = "Son Aktiviteler (RSS)"

    if films:
        status.success(f" İşlem Tamam! {len(films)} film üzerinden analiz yapılıyor.")

        with st.expander("Analiz Edilen Filmleri Gör"):
            st.dataframe(pd.DataFrame(films))

        with st.spinner(" Yapay Zeka arşivini karıştırıyor..."):
            try:
                res = get_ai_analysis(films, user, source)
                st.markdown("---")
                st.markdown(res)
            except Exception as e:
                st.error(f"AI Hatası: {e}")
    else:
        st.error(" Film bulunamadı. Kullanıcı adı doğru mu? (nick profil sayfasındaki linkin letterboxd.com/-> kısmında)")