/*
  Warnings:

  - A unique constraint covering the columns `[article_id]` on the table `NewsEventArticle` will be added. If there are existing duplicate values, this will fail.

*/
-- DropIndex
DROP INDEX "NewsEventArticle_article_id_idx";

-- CreateIndex
CREATE UNIQUE INDEX "NewsEventArticle_article_id_key" ON "NewsEventArticle"("article_id");
