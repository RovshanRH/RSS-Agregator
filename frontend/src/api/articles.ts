import { api } from "./client";
import type { Article, FeedResponse } from "../types/article";

interface ApiArticlesPage {
  data: Article[];
  page: number;
  limit: number;
  total: number;
}

async function getArticlesBySubscriptionFilter(
  filter: "sources" | "themes",
  query: string,
): Promise<ApiArticlesPage> {
  const response = await api.get<ApiArticlesPage>("/api/users/me/articles", {
    params: {
      filter,
      page: 1,
      limit: 100,
      sort: "datetime_desc",
      ...(query ? { q: query } : {}),
    },
  });
  return response.data;
}

export async function getMyFeed(
  page = 1,
  size = 10,
  q = "",
): Promise<FeedResponse> {
  const query = q.trim();

  // Без поиска используем endpoint, который объединяет подписки на источники и темы.
  if (!query) {
    const response = await api.get<ApiArticlesPage>("/api/articles/my-feed", {
      params: { page, size },
    });
    return response.data;
  }

  // Endpoint /api/articles/my-feed пока не принимает q.
  // Поэтому для поиска объединяем результаты двух поддерживаемых фильтров.
  const [sourcesPage, themesPage] = await Promise.all([
    getArticlesBySubscriptionFilter("sources", query),
    getArticlesBySubscriptionFilter("themes", query),
  ]);

  const uniqueArticles = new Map<string, Article>();
  [...sourcesPage.data, ...themesPage.data].forEach((article) => {
    uniqueArticles.set(article.id, article);
  });

  const sortedArticles = [...uniqueArticles.values()].sort(
    (a, b) =>
      new Date(b.published_at).getTime() - new Date(a.published_at).getTime(),
  );
  const start = (page - 1) * size;

  return {
    data: sortedArticles.slice(start, start + size),
    page,
    limit: size,
    total: sortedArticles.length,
  };
}
