-- AlterTable
ALTER TABLE "Feed" ADD COLUMN     "consecutive_failures" INTEGER NOT NULL DEFAULT 0,
ADD COLUMN     "is_active" BOOLEAN NOT NULL DEFAULT true,
ADD COLUMN     "last_fetch_error" TEXT;

-- CreateIndex
CREATE INDEX "Feed_is_active_title_idx" ON "Feed"("is_active", "title");
