import os
from datetime import date
from pathlib import Path
from urllib.parse import quote

import requests
import streamlit as st
from dotenv import load_dotenv

API_URL = "https://api.themoviedb.org/3/discover/movie"
POSTER_BASE = "https://image.tmdb.org/t/p/w500"
MOODS = {"Смеяться": "35", "Путешествовать": "12|878", "Разгадать тайну": "9648",
         "Сопереживать": "18|10749", "Слушать музыку": "10402"}
COMPANIES = ["Один", "Вдвоём", "С друзьями", "С семьёй"]


def fetch(url, params):
    load_dotenv(Path(__file__).with_name(".env"))
    token = os.getenv("TMDB_TOKEN", "").strip()
    if not token:
        raise ValueError("Добавь TMDB_TOKEN в локальный .env или в Secrets.")
    response = requests.get(url, params=params, timeout=10,
                            headers={"Authorization": "Bearer " + token, "accept": "application/json"})
    response.raise_for_status()
    try:
        data = response.json()
    except ValueError:
        raise ValueError("TMDB вернул нечитаемый JSON.") from None
    if not isinstance(data, dict):
        raise ValueError("Неожиданный формат данных TMDB.")
    return data


def year(movie):
    value = (movie.get("release_date") or "")[:4]
    return int(value) if len(value) == 4 and value.isdigit() else 0


def select_program(movies):
    # Берём по одному лидеру популярности из разных десятилетий.
    chosen, decades, reserve = [], set(), []
    for movie in movies:
        decade = year(movie) // 10
        if decade and decade not in decades:
            chosen.append(movie)
            decades.add(decade)
        else:
            reserve.append(movie)
        if len(chosen) == 3:
            break
    chosen.extend(reserve[:3-len(chosen)])
    return sorted(chosen, key=lambda movie: year(movie) or 9999)


def get_movies(mood, company, min_rating, year_from):
    params = {
        "language": "ru-RU", "sort_by": "popularity.desc", "include_adult": "false",
        "with_genres": "10751|16" if company == "С семьёй" else MOODS[mood],
        "vote_average.gte": min_rating, "vote_count.gte": 200,
        "primary_release_date.gte": str(year_from) + "-01-01",
        "primary_release_date.lte": date.today().isoformat(),
    }
    raw = fetch(API_URL, params)
    movies = raw.get("results")
    if not isinstance(movies, list) or not all(isinstance(m, dict) for m in movies):
        raise ValueError("В JSON нет корректного списка results.")
    return select_program(movies), raw


def explain_error(error):
    if isinstance(error, requests.HTTPError):
        code = error.response.status_code
        return {401: "401 · Проверь токен TMDB.", 429: "429 · Подожди и повтори запрос."}.get(
            code, f"Ошибка TMDB · HTTP {code}")
    if isinstance(error, requests.Timeout):
        return "TMDB не ответил за отведённое время."
    if isinstance(error, requests.RequestException):
        return "Нет связи с TMDB. Проверь подключение."
    return str(error)


@st.cache_data(ttl=300, max_entries=100)
def load_poster(path):
    if not isinstance(path, str) or not path.startswith("/") or path.count("/") != 1:
        return None
    # Браузер получает постер от Streamlit. Токен для CDN не нужен.
    try:
        response = requests.get(POSTER_BASE + "/" + quote(path[1:], safe=""), timeout=5)
        response.raise_for_status()
    except requests.RequestException:
        return None
    if response.headers.get("Content-Type", "").lower().startswith("image/"):
        return response.content or None
    return None


def main():
    st.set_page_config(page_title="Лента времени", page_icon="📽️", layout="wide")
    st.caption("КИНОКЛУБ    /    ПРОГРАММА ВЕЧЕРА")
    st.title("Лента времени")
    st.write("Три фильма об одном настроении. Если в выдаче есть разные десятилетия, покажем их по порядку.")
    with st.form("filters"):
        left, right = st.columns(2)
        mood = left.selectbox("Чего хочется?", list(MOODS))
        company = right.selectbox("С кем смотрим?", COMPANIES)
        rating = left.slider("Минимальная оценка", 1.0, 9.0, 6.5, 0.1)
        first = right.slider("Начиная с года", 1930, date.today().year, 1970)
        st.caption("Для семьи выбираем семейное кино и анимацию независимо от настроения.")
        submit = st.form_submit_button("Собрать программу", type="primary")
    if submit:
        st.session_state.pop("program", None)
        try:
            st.session_state.program = get_movies(mood, company, rating, first)
        except (ValueError, requests.RequestException) as error:
            st.error(explain_error(error))
    if "program" in st.session_state:
        movies, raw = st.session_state.program
        if not movies:
            st.warning("Ничего не нашлось. Снизь рейтинг или выбери более ранний год.")
        elif len(movies) < 3:
            st.info("В выдаче меньше трёх фильмов. Можно расширить период.")
        for movie in movies:
            st.divider()
            stamp, picture, info = st.columns([1, 1, 3])
            stamp.header(str(year(movie) or "—"))
            poster = load_poster(movie.get("poster_path"))
            if poster:
                picture.image(poster)
            else:
                picture.caption("Постер недоступен" if movie.get("poster_path") else "Постер отсутствует")
            info.subheader(movie.get("title") or "Без названия")
            score = movie.get("vote_average")
            info.caption(f"Рейтинг {score:.1f} / 10" if isinstance(score, (int, float)) else "Без оценки")
            info.write(movie.get("overview") or "Описание пока не добавлено.")
            if isinstance(movie.get("id"), int):
                info.link_button("О фильме на TMDB", f"https://www.themoviedb.org/movie/{movie['id']}")
        with st.expander("Ответ API в формате JSON"):
            st.json(raw)
    st.caption("This product uses the TMDB API but is not endorsed or certified by TMDB.")


if __name__ == "__main__":
    main()
