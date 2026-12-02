package main

import (
	"fmt"
	"os"
)

func main() {
	fmt.Fprintln(os.Stderr, "Command lama dinonaktifkan. Buat owner pertama dengan go run ./cmd/admin bootstrap-owner, lalu kelola staf melalui aplikasi.")
	os.Exit(1)
}
