/*
  Warnings:

  - You are about to drop the column `editorial_orientation` on the `Feed` table. All the data in the column will be lost.

*/
-- CreateEnum
CREATE TYPE "Role" AS ENUM ('user', 'admin');

-- CreateEnum
CREATE TYPE "SourceType" AS ENUM ('news_agency', 'newspaper', 'broadcaster', 'popular_science', 'thematic_magazine', 'general');

-- CreateEnum
CREATE TYPE "MatchReviewStatus" AS ENUM ('pending', 'accepted', 'rejected');

-- AlterTable
ALTER TABLE "Feed" DROP COLUMN "editorial_orientation",
ADD COLUMN     "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
ADD COLUMN     "editorial_note" TEXT,
ADD COLUMN     "editorial_profile" TEXT NOT NULL DEFAULT 'unknown',
ADD COLUMN     "editorial_reference" TEXT,
ADD COLUMN     "source_type" "SourceType" NOT NULL DEFAULT 'general';

-- AlterTable
ALTER TABLE "User" ADD COLUMN     "is_verified" BOOLEAN NOT NULL DEFAULT false,
ADD COLUMN     "name" TEXT,
ADD COLUMN     "role" "Role" NOT NULL DEFAULT 'user';

-- DropEnum
DROP TYPE "EditorialOrientation";

-- CreateTable
CREATE TABLE "SecurityToken" (
    "id" TEXT NOT NULL,
    "token_hash" TEXT NOT NULL,
    "purpose" TEXT NOT NULL,
    "user_id" TEXT NOT NULL,
    "expires_at" TIMESTAMP(3) NOT NULL,
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "SecurityToken_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "ArticleView" (
    "user_id" TEXT NOT NULL,
    "article_id" TEXT NOT NULL,
    "viewed_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "ArticleView_pkey" PRIMARY KEY ("user_id","article_id")
);

-- CreateTable
CREATE TABLE "Notification" (
    "id" TEXT NOT NULL,
    "user_id" TEXT NOT NULL,
    "message" TEXT NOT NULL,
    "is_read" BOOLEAN NOT NULL DEFAULT false,
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Notification_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "NewsEvent" (
    "id" TEXT NOT NULL,
    "title" TEXT NOT NULL,
    "summary" TEXT,
    "occurred_at" TIMESTAMP(3),
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "NewsEvent_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "NewsEventTheme" (
    "event_id" TEXT NOT NULL,
    "theme_id" TEXT NOT NULL,

    CONSTRAINT "NewsEventTheme_pkey" PRIMARY KEY ("event_id","theme_id")
);

-- CreateTable
CREATE TABLE "NewsEventArticle" (
    "event_id" TEXT NOT NULL,
    "article_id" TEXT NOT NULL,
    "match_score" DOUBLE PRECISION,
    "match_method" TEXT,
    "review_status" "MatchReviewStatus" NOT NULL DEFAULT 'pending',
    "matched_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "NewsEventArticle_pkey" PRIMARY KEY ("event_id","article_id")
);

-- CreateTable
CREATE TABLE "FavoriteTheme" (
    "user_id" TEXT NOT NULL,
    "theme_id" TEXT NOT NULL,
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "FavoriteTheme_pkey" PRIMARY KEY ("user_id","theme_id")
);

-- CreateIndex
CREATE UNIQUE INDEX "SecurityToken_token_hash_key" ON "SecurityToken"("token_hash");

-- CreateIndex
CREATE INDEX "SecurityToken_user_id_purpose_idx" ON "SecurityToken"("user_id", "purpose");

-- CreateIndex
CREATE INDEX "ArticleView_user_id_viewed_at_idx" ON "ArticleView"("user_id", "viewed_at");

-- CreateIndex
CREATE INDEX "Notification_user_id_created_at_idx" ON "Notification"("user_id", "created_at");

-- CreateIndex
CREATE INDEX "NewsEvent_created_at_idx" ON "NewsEvent"("created_at");

-- CreateIndex
CREATE INDEX "NewsEvent_occurred_at_idx" ON "NewsEvent"("occurred_at");

-- CreateIndex
CREATE INDEX "NewsEventTheme_theme_id_idx" ON "NewsEventTheme"("theme_id");

-- CreateIndex
CREATE INDEX "NewsEventArticle_article_id_idx" ON "NewsEventArticle"("article_id");

-- CreateIndex
CREATE INDEX "NewsEventArticle_event_id_review_status_idx" ON "NewsEventArticle"("event_id", "review_status");

-- CreateIndex
CREATE INDEX "Article_published_at_idx" ON "Article"("published_at");

-- AddForeignKey
ALTER TABLE "SecurityToken" ADD CONSTRAINT "SecurityToken_user_id_fkey" FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ArticleView" ADD CONSTRAINT "ArticleView_user_id_fkey" FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ArticleView" ADD CONSTRAINT "ArticleView_article_id_fkey" FOREIGN KEY ("article_id") REFERENCES "Article"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Notification" ADD CONSTRAINT "Notification_user_id_fkey" FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "NewsEventTheme" ADD CONSTRAINT "NewsEventTheme_event_id_fkey" FOREIGN KEY ("event_id") REFERENCES "NewsEvent"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "NewsEventTheme" ADD CONSTRAINT "NewsEventTheme_theme_id_fkey" FOREIGN KEY ("theme_id") REFERENCES "Theme"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "NewsEventArticle" ADD CONSTRAINT "NewsEventArticle_event_id_fkey" FOREIGN KEY ("event_id") REFERENCES "NewsEvent"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "NewsEventArticle" ADD CONSTRAINT "NewsEventArticle_article_id_fkey" FOREIGN KEY ("article_id") REFERENCES "Article"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "FavoriteTheme" ADD CONSTRAINT "FavoriteTheme_user_id_fkey" FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "FavoriteTheme" ADD CONSTRAINT "FavoriteTheme_theme_id_fkey" FOREIGN KEY ("theme_id") REFERENCES "Theme"("id") ON DELETE CASCADE ON UPDATE CASCADE;
