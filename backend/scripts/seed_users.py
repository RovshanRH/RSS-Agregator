import asyncio

from prisma import Prisma
from prisma.enums import Role
from passlib.context import CryptContext


pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
)


USERS_DATA = [
    {
        "email": "anna@example.com",
        "password": "password",
    },
    {
        "email": "nastya@example.com",
        "password": "password",
    },
    {
        "email": "rovshan@example.com",
        "password": "password",
    },
    {
        "email": "admin@example.com",
        "password": "adminpassword",
        "name": "Test Administrator",
        "role": Role.admin,
    },
]


async def seed_users(db):
    for user_data in USERS_DATA:

        existing = await db.user.find_unique(
            where={"email": user_data["email"]}
        )

        if existing:
            if (
                user_data.get("role") == Role.admin
                and existing.role != Role.admin
            ):
                await db.user.update(
                    where={"id": existing.id},
                    data={"role": Role.admin},
                )

                print(
                    f" Пользователю {existing.email} "
                    "назначена роль admin"
                )
            else:
                print(
                    f" Пользователь {user_data['email']} "
                    "уже существует"
                )

            continue

        data = {
            "email": user_data["email"],
            "hashed_password": pwd_context.hash(
                user_data["password"]
            ),
            "role": user_data.get("role", Role.user),
        }

        if user_data.get("name"):
            data["name"] = user_data["name"]

        user = await db.user.create(data=data)

        print(f" Создан пользователь: {user.email}")


async def main():
    db = Prisma()
    await db.connect()

    try:
        await seed_users(db)
        print("\n Пользователи обработаны")
    finally:
        await db.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
