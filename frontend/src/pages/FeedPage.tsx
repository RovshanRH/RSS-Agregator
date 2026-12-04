import { useQuery } from "@tanstack/react-query";
import { getMyFeed } from "../api/articles";
import { addToFavorites } from "../api/favorites";

function FeedPage() {
  const {
    data,
    isLoading,
    isError
  } = useQuery({
    queryKey: ["my-feed"],
    queryFn: () => getMyFeed(1, 10)
  });

  if (isLoading) {
    return <p>Загрузка новостей...</p>;
  }

  if (isError) {
    return <p>Не удалось загрузить новости.</p>;
  }

  return (
    <main>
      <h1>Новостная лента</h1>

      <p>
        Найдено новостей: {data?.total ?? 0}
      </p>

      <div>
        {data?.data.map((article) => (
          <article key={article.id}>
            <h2>{article.title}</h2>

            <p>
              Источник: {article.feed?.title}
            </p>

            <p>
              {article.published_at}
            </p>

            <button
              onClick={() => addToFavorites(article.id)}
            >
              ☆ В избранное
            </button>

            <a
              href={article.link}
              target="_blank"
              rel="noreferrer"
            >
              Читать оригинал
            </a>

            <hr />
          </article>
        ))}
      </div>
    </main>
  );
}

export default FeedPage;