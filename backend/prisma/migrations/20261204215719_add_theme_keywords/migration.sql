-- AlterTable
ALTER TABLE "Theme" ADD COLUMN     "keywords" TEXT[] DEFAULT ARRAY[]::TEXT[];
