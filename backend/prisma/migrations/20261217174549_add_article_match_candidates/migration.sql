-- CreateEnum
CREATE TYPE "MatchCandidateStatus" AS ENUM ('pending', 'accepted', 'related', 'rejected');

-- CreateTable
CREATE TABLE "ArticleMatchCandidate" (
    "id" TEXT NOT NULL,
    "article_a_id" TEXT NOT NULL,
    "article_b_id" TEXT NOT NULL,
    "score" DOUBLE PRECISION NOT NULL,
    "text_score" DOUBLE PRECISION NOT NULL,
    "title_score" DOUBLE PRECISION NOT NULL,
    "summary_score" DOUBLE PRECISION NOT NULL,
    "theme_score" DOUBLE PRECISION NOT NULL,
    "time_score" DOUBLE PRECISION NOT NULL,
    "hours_difference" DOUBLE PRECISION NOT NULL,
    "shared_themes" TEXT[] DEFAULT ARRAY[]::TEXT[],
    "match_method" TEXT NOT NULL,
    "review_status" "MatchCandidateStatus" NOT NULL DEFAULT 'pending',
    "event_id" TEXT,
    "reviewed_by_id" TEXT,
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP(3) NOT NULL,
    "reviewed_at" TIMESTAMP(3),

    CONSTRAINT "ArticleMatchCandidate_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE INDEX "ArticleMatchCandidate_review_status_created_at_idx" ON "ArticleMatchCandidate"("review_status", "created_at");

-- CreateIndex
CREATE INDEX "ArticleMatchCandidate_score_idx" ON "ArticleMatchCandidate"("score");

-- CreateIndex
CREATE INDEX "ArticleMatchCandidate_event_id_idx" ON "ArticleMatchCandidate"("event_id");

-- CreateIndex
CREATE UNIQUE INDEX "ArticleMatchCandidate_article_a_id_article_b_id_key" ON "ArticleMatchCandidate"("article_a_id", "article_b_id");

-- AddForeignKey
ALTER TABLE "ArticleMatchCandidate" ADD CONSTRAINT "ArticleMatchCandidate_article_a_id_fkey" FOREIGN KEY ("article_a_id") REFERENCES "Article"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ArticleMatchCandidate" ADD CONSTRAINT "ArticleMatchCandidate_article_b_id_fkey" FOREIGN KEY ("article_b_id") REFERENCES "Article"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ArticleMatchCandidate" ADD CONSTRAINT "ArticleMatchCandidate_event_id_fkey" FOREIGN KEY ("event_id") REFERENCES "NewsEvent"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ArticleMatchCandidate" ADD CONSTRAINT "ArticleMatchCandidate_reviewed_by_id_fkey" FOREIGN KEY ("reviewed_by_id") REFERENCES "User"("id") ON DELETE SET NULL ON UPDATE CASCADE;
