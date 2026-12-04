CREATE TABLE IF NOT EXISTS "User" (
    "id" TEXT NOT NULL,
    "email" TEXT NOT NULL UNIQUE,
    "hashed_password" TEXT NOT NULL,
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

-- Неявная таблица связи многие-ко-многим Article <-> Theme (генерируется Prisma)
CREATE TABLE IF NOT EXISTS "_ArticleToTheme" (
    "A" TEXT NOT NULL,
    "B" TEXT NOT NULL
);


CREATE INDEX IF NOT EXISTS "Article_feed_id_published_at_idx" ON "Article"("feed_id", "published_at");

CREATE INDEX IF NOT EXISTS "RefreshToken_user_id_idx" ON "RefreshToken"("user_id");

CREATE UNIQUE INDEX IF NOT EXISTS "_ArticleToTheme_AB_unique" ON "_ArticleToTheme"("A", "B");


ALTER TABLE "Article" 
    ADD CONSTRAINT IF NOT EXISTS "Article_feed_id_fkey" 
    FOREIGN KEY ("feed_id") REFERENCES "Feed"("id") ON DELETE CASCADE;

ALTER TABLE "RefreshToken" 
    ADD CONSTRAINT IF NOT EXISTS "RefreshToken_user_id_fkey" 
    FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE;

ALTER TABLE "Subscription" 
    ADD CONSTRAINT IF NOT EXISTS "Subscription_user_id_fkey" 
    FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE,
    ADD CONSTRAINT IF NOT EXISTS "Subscription_feed_id_fkey" 
    FOREIGN KEY ("feed_id") REFERENCES "Feed"("id") ON DELETE CASCADE;

ALTER TABLE "ThemeSubscription" 
    ADD CONSTRAINT IF NOT EXISTS "ThemeSubscription_user_id_fkey" 
    FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE,
    ADD CONSTRAINT IF NOT EXISTS "ThemeSubscription_theme_id_fkey" 
    FOREIGN KEY ("theme_id") REFERENCES "Theme"("id") ON DELETE CASCADE;

ALTER TABLE "Favorite" 
    ADD CONSTRAINT IF NOT EXISTS "Favorite_user_id_fkey" 
    FOREIGN KEY ("user_id") REFERENCES "User"("id") ON DELETE CASCADE,
    ADD CONSTRAINT IF NOT EXISTS "Favorite_article_id_fkey" 
    FOREIGN KEY ("article_id") REFERENCES "Article"("id") ON DELETE CASCADE;

ALTER TABLE "_ArticleToTheme" 
    ADD CONSTRAINT IF NOT EXISTS "_ArticleToTheme_A_fkey" 
    FOREIGN KEY ("A") REFERENCES "Article"("id") ON DELETE CASCADE,
    ADD CONSTRAINT IF NOT EXISTS "_ArticleToTheme_B_fkey" 
    FOREIGN KEY ("B") REFERENCES "Theme"("id") ON DELETE CASCADE;