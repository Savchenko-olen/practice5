import matplotlib.pyplot as plt
import pandas as pd
import requests
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from app import API_URL, fetch, explain_error


def main():
    rows = []
    try:
        data = fetch(API_URL, {"language": "ru-RU", "sort_by": "popularity.desc",
                               "vote_count.gte": 1000, "include_adult": "false"})
        for movie in (data.get("results") or [])[:20]:
            if not isinstance(movie, dict) or not isinstance(movie.get("id"), int):
                continue
            item = fetch(f"https://api.themoviedb.org/3/movie/{movie['id']}", {"language": "ru-RU"})
            if (item.get("budget") or 0) > 0 and (item.get("revenue") or 0) > 0:
                rows.append({k: item.get(k) for k in ("title", "budget", "revenue")})
    except (ValueError, requests.RequestException) as error:
        print(explain_error(error))
    if len({r["budget"] for r in rows}) < 2:
        print("Для сравнения нужны хотя бы два разных бюджета.")
        return
    frame = pd.DataFrame(rows).sort_values("budget")
    print(frame)
    x, y = frame[["budget"]], frame["revenue"]
    model = LinearRegression().fit(x, y)
    predicted = model.predict(x)
    print("MAE на обучающей выборке:", mean_absolute_error(y, predicted))
    plt.scatter(frame["budget"], y)
    plt.plot(frame["budget"], predicted, color="firebrick")
    plt.xlabel("Бюджет")
    plt.ylabel("Сборы")
    plt.show()


if __name__ == "__main__":
    main()