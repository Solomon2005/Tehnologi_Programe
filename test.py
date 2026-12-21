
import hashlib
import time
import requests


class Block:
    """Один блок цепочки блокчейна."""

    NUM_ZEROS = 4

    def __init__(
        self, index, surname, group, prev_hash,
        message="Привет, блокчейн!", timestamp=None, nonce=0
    ):
        self.index = index
        self.surname = surname
        self.group = group
        self.message = message
        self.prev_hash = prev_hash
        self.timestamp = timestamp if timestamp is not None else time.time()
        self.nonce = nonce
        self.hash = None

    @property
    def data(self):
        """Данные блока."""
        return f"{self.surname}, группа {self.group} — {self.message}"

    def header(self):
        """Формирует заголовок блока для вычисления хэша."""
        return (
            f"{self.index}|{self.prev_hash}|{self.data}|"
            f"{self.timestamp}|{self.nonce}"
        )

    def calc_hash(self):
        """Вычисляет SHA-256 от заголовка блока."""
        header = self.header()
        return hashlib.sha256(header.encode("utf-8")).hexdigest()

    def mine(self):
        """Ищет хэш, который начинается с четырёх нулей."""
        while True:
            current_hash = self.calc_hash()

            if current_hash.startswith("0" * Block.NUM_ZEROS):
                self.hash = current_hash
                return self.nonce, self.hash

            self.nonce += 1

    def to_dict(self):
        """Преобразует блок в словарь для отправки на сервер."""
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "surname": self.surname,
            "group": self.group,
            "prev_hash": self.prev_hash,
            "nonce": self.nonce,
            "hash": self.hash
        }


class StudentClient:
    """Клиент студента для работы с блокчейном."""

    def __init__(self, server_url, surname, group):
        url = server_url.strip().rstrip("/")

        if not url.startswith("http://") and not url.startswith("https://"):
            url = "http://" + url

        self.server = url
        self.surname = surname
        self.group = group

    def get_last_block(self):
        """Получает последний блок цепочки."""
        return requests.get(
            f"{self.server}/last_block",
            timeout=10
        ).json()

    def create_block(self, last, message):
        """Создаёт новый блок на основе последнего блока цепочки."""
        block = Block(
            last["index"] + 1,
            self.surname,
            self.group,
            last["hash"],
            message=message
        )

        return block

    def submit(self, block):
        """Отправляет блок на сервер преподавателя."""
        response = requests.post(
            f"{self.server}/add_block",
            json=block.to_dict(),
            timeout=10
        )

        return response.status_code, response.json()

    def show_chain(self):
        """Показывает текущую цепочку блокчейна."""
        chain = requests.get(
            f"{self.server}/chain",
            timeout=10
        ).json()["chain"]

        print("\nТекущая цепочка преподавателя:")

        for block in chain:
            if block["index"] == 0:
                who = "ГЕНЕЗИС"
            else:
                who = f"{block['surname']} (гр. {block['group']})"

            print(
                f"  #{block['index']:>2}  {who:<30} "
                f"hash={block['hash'][:12]}…  "
                f"prev={block['prev_hash'][:12]}…"
            )

    def run(self, message="Привет, блокчейн!"):
        """Запускает создание и отправку блока."""
        print(
            f"Подключаюсь к {self.server}  "
            f"как  {self.surname} (гр. {self.group})"
        )

        for attempt in range(1, 6):
            last = self.get_last_block()
            block = self.create_block(last, message)

            print(
                f"[Попытка {attempt}] Майнинг блока #{block.index} … "
                f"(ищем хэш с {Block.NUM_ZEROS} нулями)"
            )

            nonce, block_hash = block.mine()

            print(
                f"  Найден nonce={nonce}, "
                f"hash={block_hash[:20]}…  отправляем преподавателю…"
            )

            status, result = self.submit(block)

            if result.get("accepted"):
                print(
                    f"\n✔ БЛОК ПРИНЯТ! Ваш блок #{result['index']} "
                    f"добавлен в цепочку. "
                    f"Длина цепочки: {result['chain_length']}."
                )
                break

            print(f"✖ Блок отклонён: {result.get('reason')}")

            if status == 409 and "last_block" in result:
                print("  Цепочка изменилась — перемайниваем…")
                continue

            break

        self.show_chain()


if __name__ == "__main__":
    # Укажи свои настоящие фамилию и группу.
    client = StudentClient(
        server_url="http://10.39.120.52:5000",
        surname="Усатый Семён",
        group="ОКБП401-итмп"
    )

    client.run("я таджик")