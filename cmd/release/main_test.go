package main

import (
	"archive/tar"
	"bytes"
	"compress/gzip"
	"crypto/sha256"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestArchiveDeterministicAndChecksummed(t *testing.T) {
	files := map[string]entry{"frontend/login.html": {[]byte("public\n"), 0644}, "bin/ulaundry-server": {[]byte("ELF-fixture"), 0755}}
	files["SHA256SUMS"] = entry{checksums(files), 0644}
	var first, second bytes.Buffer
	epoch := time.Unix(1700000000, 0).UTC()
	if err := writeArchive(&first, "ulaundry-fixture-linux-amd64", files, epoch); err != nil {
		t.Fatal(err)
	}
	if err := writeArchive(&second, "ulaundry-fixture-linux-amd64", files, epoch); err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(first.Bytes(), second.Bytes()) {
		t.Fatal("archive depends on map iteration or wall clock")
	}
	gz, err := gzip.NewReader(&first)
	if err != nil {
		t.Fatal(err)
	}
	defer gz.Close()
	tr := tar.NewReader(gz)
	count := 0
	for {
		h, err := tr.Next()
		if err == io.EOF {
			break
		}
		if err != nil {
			t.Fatal(err)
		}
		count++
		name := strings.TrimPrefix(h.Name, "ulaundry-fixture-linux-amd64/")
		v, ok := files[name]
		if !ok || h.Mode != v.mode || !h.ModTime.Equal(epoch) || h.Uid != 0 || h.Gid != 0 || h.Typeflag != tar.TypeReg {
			t.Fatal("unsafe archive metadata", h.Name)
		}
		b, err := io.ReadAll(tr)
		if err != nil || !bytes.Equal(b, v.data) {
			t.Fatal("archive payload changed")
		}
	}
	if count != 3 {
		t.Fatal(count)
	}
	hash := sha256.Sum256(files["frontend/login.html"].data)
	if !bytes.Contains(files["SHA256SUMS"].data, []byte(fmt.Sprintf("%x  frontend/login.html\n", hash))) {
		t.Fatal("missing checksum")
	}
}
func TestPackagePathsAndPrivateFiles(t *testing.T) {
	root := t.TempDir()
	if err := os.WriteFile(filepath.Join(root, "public.js"), []byte("one\r\ntwo\n"), 0644); err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"../private.env", "/private.env", "frontend/../../private.env", "frontend\\private.js", "public.js\n"} {
		if _, err := readRegular(root, name); err == nil {
			t.Fatal("unsafe path accepted", name)
		}
	}
	b, err := readRegular(root, "public.js")
	if err != nil || string(b) != "one\ntwo\n" {
		t.Fatal("line-ending normalization", err)
	}
	if err := writeArchive(io.Discard, "fixture", map[string]entry{"../private.env": {[]byte("private"), 0644}}, time.Unix(0, 0)); err == nil {
		t.Fatal("archive traversal accepted")
	}
	if err := os.Symlink(filepath.Join(root, "public.js"), filepath.Join(root, "link.js")); err == nil {
		if _, err := readRegular(root, "link.js"); err == nil {
			t.Fatal("symlink included")
		}
	}
}
func TestControlledBuildEnvironment(t *testing.T) {
	env := buildEnv([]string{"PATH=synthetic", "GOFLAGS=-race", "CGO_ENABLED=1", "GOOS=windows", "GOWORK=private.work"}, "amd64")
	joined := strings.Join(env, "\n")
	for _, bad := range []string{"-race", "CGO_ENABLED=1", "GOOS=windows", "private.work"} {
		if strings.Contains(joined, bad) {
			t.Fatal("ambient build option retained")
		}
	}
	for _, required := range []string{"CGO_ENABLED=0", "GOOS=linux", "GOAMD64=v1", "GOWORK=off", "GOTOOLCHAIN=local"} {
		if !strings.Contains(joined, required) {
			t.Fatal("build option missing", required)
		}
	}
	for _, version := range []string{"", "../release", "../../etc", "a/b", "UPPER", "a\n"} {
		if versionPattern.MatchString(version) {
			t.Fatal("unsafe version", version)
		}
	}
}
