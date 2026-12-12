DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'Role') THEN
        CREATE TYPE "Role" AS ENUM ('user', 'admin');
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS "User" (
    "id" TEXT NOT NULL,
    "email" TEXT NOT NULL UNIQUE,
    "hashed_password" TEXT NOT NULL,
    "name" TEXT,
    "role" "Role" NOT NULL DEFAULT 'user',
    "is_verified" BOOLEAN NOT NULL DEFAULT FALSE,
    "createdAt" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "User_pkey" PRIMARY KEY ("id")
);

CREATE TABLE IF NOT EXISTS "Feed" (
    "id" TEXT NOT NULL,
    "url" TEXT NOT NULL UNIQUE,
    "title" TEXT NOT NULL,
    "description" TEXT,
    "last_fetched_at" TIMESTAMPTZ,
    "createdAt" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "Feed_pkey" PRIMARY KEY ("id")
);

CREATE TABLE IF NOT EXISTS "Theme" (
    "id" TEXT NOT NULL,
    "name" TEXT NOT NULL UNIQUE,
    "createdAt" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "Theme_pkey" PRIMARY KEY ("id")
);

CREATE TABLE IF NOT EXISTS "Article" (
    "id" TEXT NOT NULL,
    "feed_id" TEXT NOT NULL,
    "title" TEXT NOT NULL,
    "link" TEXT NOT NULL UNIQUE,
    "summary" TEXT,
    "published_at" TIMESTAMPTZ NOT NULL,
    "createdAt" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "Article_pkey" PRIMARY KEY ("id")
);

CREATE TABLE IF NOT EXISTS "RefreshToken" (
    "id" TEXT NOT NULL,
    "token" TEXT NOT NULL UNIQUE,
    "user_id" TEXT NOT NULL,
    "device_info" TEXT,
    "ip_address" TEXT,
    "expires_at" TIMESTAMPTZ NOT NULL,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "RefreshToken_pkey" PRIMARY KEY ("id")
);

CREATE TABLE IF NOT EXISTS "SecurityToken" (
    "id" TEXT NOT NULL,
    "token_hash" TEXT NOT NULL UNIQUE,
    "purpose" TEXT NOT NULL,
    "user_id" TEXT NOT NULL,
    "expires_at" TIMESTAMPTZ NOT NULL,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "SecurityToken_pkey" PRIMARY KEY ("id"),
    CONSTRAINT "SecurityToken_user_id_fkey"
        FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS "Subscription" (
    "user_id" TEXT NOT NULL,
    "feed_id" TEXT NOT NULL,
    CONSTRAINT "Subscription_pkey" PRIMARY KEY ("user_id", "feed_id")
);

CREATE TABLE IF NOT EXISTS "ThemeSubscription" (
    "user_id" TEXT NOT NULL,
    "theme_id" TEXT NOT NULL,
    CONSTRAINT "ThemeSubscription_pkey" PRIMARY KEY ("user_id", "theme_id")
);

CREATE TABLE IF NOT EXISTS "Favorite" (
    "user_id" TEXT NOT NULL,
    "article_id" TEXT NOT NULL,
    "added_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "Favorite_pkey" PRIMARY KEY ("user_id", "article_id")
);

CREATE TABLE IF NOT EXISTS "ArticleView" (
    "user_id" TEXT NOT NULL,
    "article_id" TEXT NOT NULL,
    "viewed_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "ArticleView_pkey" PRIMARY KEY ("user_id", "article_id"),
    CONSTRAINT "ArticleView_user_id_fkey"
        FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE,
    CONSTRAINT "ArticleView_article_id_fkey"
        FOREIGN KEY ("article_id") REFERENCES "Article"("id") ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS "Notification" (
    "id" TEXT NOT NULL,
    "user_id" TEXT NOT NULL,
    "message" TEXT NOT NULL,
    "is_read" BOOLEAN NOT NULL DEFAULT FALSE,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "Notification_pkey" PRIMARY KEY ("id"),
    CONSTRAINT "Notification_user_id_fkey"
        FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE
);

-- Неявная таблица связи многие-ко-многим Article <-> Theme (генерируется Prisma)
CREATE TABLE IF NOT EXISTS "_ArticleToTheme" (
    "A" TEXT NOT NULL,
    "B" TEXT NOT NULL
);


CREATE INDEX IF NOT EXISTS "Article_feed_id_published_at_idx" ON "Article"("feed_id", "published_at");
CREATE INDEX IF NOT EXISTS "Article_published_at_idx" ON "Article"("published_at");

CREATE INDEX IF NOT EXISTS "RefreshToken_user_id_idx" ON "RefreshToken"("user_id");
CREATE INDEX IF NOT EXISTS "SecurityToken_user_id_purpose_idx" ON "SecurityToken"("user_id", "purpose");
CREATE INDEX IF NOT EXISTS "ArticleView_user_id_viewed_at_idx" ON "ArticleView"("user_id", "viewed_at");
CREATE INDEX IF NOT EXISTS "Notification_user_id_created_at_idx" ON "Notification"("user_id", "created_at");

CREATE UNIQUE INDEX IF NOT EXISTS "_ArticleToTheme_AB_unique" ON "_ArticleToTheme"("A", "B");


DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'Article_feed_id_fkey') THEN
        ALTER TABLE "Article" ADD CONSTRAINT "Article_feed_id_fkey"
        FOREIGN KEY ("feed_id") REFERENCES "Feed"("id") ON DELETE CASCADE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'RefreshToken_user_id_fkey') THEN
        ALTER TABLE "RefreshToken" ADD CONSTRAINT "RefreshToken_user_id_fkey"
        FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'Subscription_user_id_fkey') THEN
        ALTER TABLE "Subscription" ADD CONSTRAINT "Subscription_user_id_fkey"
        FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'Subscription_feed_id_fkey') THEN
        ALTER TABLE "Subscription" ADD CONSTRAINT "Subscription_feed_id_fkey"
        FOREIGN KEY ("feed_id") REFERENCES "Feed"("id") ON DELETE CASCADE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ThemeSubscription_user_id_fkey') THEN
        ALTER TABLE "ThemeSubscription" ADD CONSTRAINT "ThemeSubscription_user_id_fkey"
        FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ThemeSubscription_theme_id_fkey') THEN
        ALTER TABLE "ThemeSubscription" ADD CONSTRAINT "ThemeSubscription_theme_id_fkey"
        FOREIGN KEY ("theme_id") REFERENCES "Theme"("id") ON DELETE CASCADE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'Favorite_user_id_fkey') THEN
        ALTER TABLE "Favorite" ADD CONSTRAINT "Favorite_user_id_fkey"
        FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'Favorite_article_id_fkey') THEN
        ALTER TABLE "Favorite" ADD CONSTRAINT "Favorite_article_id_fkey"
        FOREIGN KEY ("article_id") REFERENCES "Article"("id") ON DELETE CASCADE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = '_ArticleToTheme_A_fkey') THEN
        ALTER TABLE "_ArticleToTheme" ADD CONSTRAINT "_ArticleToTheme_A_fkey"
        FOREIGN KEY ("A") REFERENCES "Article"("id") ON DELETE CASCADE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = '_ArticleToTheme_B_fkey') THEN
        ALTER TABLE "_ArticleToTheme" ADD CONSTRAINT "_ArticleToTheme_B_fkey"
        FOREIGN KEY ("B") REFERENCES "Theme"("id") ON DELETE CASCADE;
    END IF;
END $$;