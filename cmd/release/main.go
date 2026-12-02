// Command release creates a versioned Linux bundle without changing runtime code.
package main

import (
	"archive/tar"
	"bytes"
	"compress/gzip"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"io/fs"
	"os"
	"os/exec"
	"path"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"
)

type schemaPolicy struct {
	Minimum int `json:"minimum"`
	Maximum int `json:"maximum"`
}
type metadata struct {
	Release   string       `json:"release"`
	Commit    string       `json:"commit"`
	Dirty     bool         `json:"dirty"`
	Toolchain string       `json:"toolchain"`
	Target    string       `json:"target"`
	Epoch     int64        `json:"source_date_epoch"`
	Worker    string       `json:"worker_version"`
	Schema    schemaPolicy `json:"schema"`
}
type entry struct {
	data []byte
	mode int64
}

var versionPattern = regexp.MustCompile(`^[a-z0-9][a-z0-9._-]{0,59}$`)
var workerPattern = regexp.MustCompile(`(?m)^const VERSION = '[^']+';`)

func main() {
	if err := run(os.Args[1:], os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
func run(args []string, out io.Writer) error {
	flags := flag.NewFlagSet("release", flag.ContinueOnError)
	version := flags.String("version", "", "ID rilis unik, huruf kecil/angka/titik/dash/underscore")
	arch := flags.String("arch", "amd64", "amd64 atau arm64")
	output := flags.String("out", "../.cache/releases", "direktori output, di luar source repository")
	allowDirty := flags.Bool("allow-dirty", false, "hanya verifikasi lokal; artifact ditandai dirty")
	if err := flags.Parse(args); err != nil {
		return err
	}
	if flags.NArg() != 0 || !versionPattern.MatchString(*version) || (*arch != "amd64" && *arch != "arm64") {
		return errors.New("version wajib ID aman dan arch hanya amd64/arm64")
	}
	root, err := os.Getwd()
	if err != nil {
		return err
	}
	mod, err := os.ReadFile(filepath.Join(root, "go.mod"))
	if err != nil {
		return err
	}
	if !bytes.HasPrefix(mod, []byte("module ulaundry")) {
		return errors.New("jalankan dari root repository ULaundry")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Minute)
	defer cancel()
	command := func(name string, args ...string) (string, error) {
		c := exec.CommandContext(ctx, name, args...)
		c.Dir = root
		b, e := c.CombinedOutput()
		if e != nil {
			return "", fmt.Errorf("%s gagal: %w\n%s", name, e, b)
		}
		return strings.TrimSpace(string(b)), nil
	}
	status, err := command("git", "status", "--porcelain", "--untracked-files=normal")
	if err != nil {
		return err
	}
	if status != "" && !*allowDirty {
		return errors.New("production build memerlukan working tree bersih; --allow-dirty hanya untuk verifikasi")
	}
	commit, err := command("git", "rev-parse", "HEAD")
	if err != nil {
		return err
	}
	epochRaw, err := command("git", "show", "-s", "--format=%ct", "HEAD")
	if err != nil {
		return err
	}
	epoch, err := strconv.ParseInt(epochRaw, 10, 64)
	if err != nil || epoch < 0 {
		return errors.New("timestamp commit tidak valid")
	}
	toolchain, err := command("go", "env", "GOVERSION")
	if err != nil {
		return err
	}
	goVersion := regexp.MustCompile(`(?m)^go ([0-9.]+)\r?$`).FindSubmatch(mod)
	if len(goVersion) != 2 || toolchain != "go"+string(goVersion[1]) {
		return errors.New("toolchain wajib sama persis dengan versi go.mod")
	}
	if _, err := command("go", "mod", "verify"); err != nil {
		return err
	}
	var policy schemaPolicy
	policyBytes, err := os.ReadFile("deploy/schema.json")
	if err != nil {
		return err
	}
	if err := json.Unmarshal(policyBytes, &policy); err != nil {
		return err
	}
	migrations, err := filepath.Glob("migrations/*.up.sql")
	if err != nil {
		return err
	}
	if policy.Maximum < 1 || policy.Maximum != len(migrations) || policy.Minimum != policy.Maximum {
		return errors.New("schema policy harus ditinjau dan cocok dengan migration catalog")
	}
	id := "ulaundry-" + *version + "-linux-" + *arch
	outDir, err := filepath.Abs(*output)
	if err != nil {
		return err
	}
	rel, err := filepath.Rel(root, outDir)
	if err != nil {
		return err
	}
	if rel != ".." && !strings.HasPrefix(rel, ".."+string(filepath.Separator)) {
		return errors.New("output harus di luar repository agar artifact tidak masuk source/Git")
	}
	if err := os.MkdirAll(outDir, 0755); err != nil {
		return err
	}
	destination := filepath.Join(outDir, id+".tar.gz")
	if _, err := os.Lstat(destination); !errors.Is(err, fs.ErrNotExist) {
		return errors.New("artifact sudah ada atau tidak dapat diperiksa; gunakan direktori output baru")
	}
	stage, err := os.MkdirTemp(outDir, ".ulaundry-build-")
	if err != nil {
		return err
	}
	// Deletion is confined to the fresh staging directory inside the explicit outDir.
	stageRel, err := filepath.Rel(outDir, stage)
	if err != nil || strings.HasPrefix(stageRel, "..") || filepath.IsAbs(stageRel) {
		return errors.New("staging keluar dari output directory")
	}
	defer os.RemoveAll(stage)
	files, err := collect(root)
	if err != nil {
		return err
	}
	worker := "release-" + *version
	sw := files["frontend/sw.js"]
	if len(workerPattern.FindAll(sw.data, -1)) != 1 {
		return errors.New("versi worker harus mempunyai tepat satu deklarasi")
	}
	sw.data = workerPattern.ReplaceAll(sw.data, []byte("const VERSION = '"+worker+"';"))
	files["frontend/sw.js"] = sw
	for _, name := range []string{"server", "migrate", "admin"} {
		binary := filepath.Join(stage, "ulaundry-"+name)
		c := exec.CommandContext(ctx, "go", "build", "-mod=readonly", "-trimpath", "-buildvcs=false", "-ldflags=-s -w -buildid=", "-o", binary, "./cmd/"+name)
		c.Dir = root
		c.Env = buildEnv(os.Environ(), *arch)
		if b, err := c.CombinedOutput(); err != nil {
			return fmt.Errorf("build %s gagal: %w\n%s", name, err, b)
		}
		data, err := os.ReadFile(binary)
		if err != nil {
			return err
		}
		files["bin/ulaundry-"+name] = entry{data, 0755}
	}
	meta := metadata{id, commit, status != "", toolchain, "linux/" + *arch, epoch, worker, policy}
	b, err := json.MarshalIndent(meta, "", "  ")
	if err != nil {
		return err
	}
	files["release.json"] = entry{append(b, '\n'), 0644}
	files["SHA256SUMS"] = entry{checksums(files), 0644}
	archive := filepath.Join(stage, id+".tar.gz")
	f, err := os.Create(archive)
	if err != nil {
		return err
	}
	writeErr := writeArchive(f, id, files, time.Unix(epoch, 0).UTC())
	if err := errors.Join(writeErr, f.Close()); err != nil {
		return err
	}
	b, err = os.ReadFile(archive)
	if err != nil {
		return err
	}
	hash := sha256.Sum256(b)
	if err := os.Rename(archive, destination); err != nil {
		return err
	}
	if err := os.WriteFile(destination+".sha256", []byte(hex.EncodeToString(hash[:])+"  "+filepath.Base(destination)+"\n"), 0644); err != nil {
		return err
	}
	fmt.Fprintf(out, "%s\nsha256=%x\ndirty=%t schema=%d..%d worker=%s\n", destination, hash, meta.Dirty, policy.Minimum, policy.Maximum, worker)
	return nil
}

func buildEnv(env []string, arch string) []string {
	settings := map[string]string{"CGO_ENABLED": "0", "GOOS": "linux", "GOARCH": arch, "GOAMD64": "v1", "GOARM64": "v8.0", "GOENV": "off", "GOWORK": "off", "GOFLAGS": "", "GOEXPERIMENT": "", "GOTOOLCHAIN": "local"}
	var result []string
	for _, value := range env {
		key, _, _ := strings.Cut(value, "=")
		if _, overridden := settings[strings.ToUpper(key)]; !overridden {
			result = append(result, value)
		}
	}
	for _, key := range sortedKeys(settings) {
		result = append(result, key+"="+settings[key])
	}
	return result
}
func sortedKeys[T any](values map[string]T) []string {
	keys := make([]string, 0, len(values))
	for k := range values {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	return keys
}
func readRegular(root, name string) ([]byte, error) {
	if !fs.ValidPath(name) || strings.ContainsAny(name, "\\\r\n") {
		return nil, errors.New("path paket tidak valid")
	}
	// Reject symlinks in any component, including symlinked frontend directories.
	current := root
	for _, part := range strings.Split(name, "/") {
		current = filepath.Join(current, part)
		info, err := os.Lstat(current)
		if err != nil {
			return nil, err
		}
		if info.Mode()&os.ModeSymlink != 0 {
			return nil, errors.New("symlink tidak boleh masuk paket")
		}
	}
	info, err := os.Stat(current)
	if err != nil {
		return nil, err
	}
	if !info.Mode().IsRegular() {
		return nil, errors.New("input paket wajib file reguler")
	}
	b, err := os.ReadFile(current)
	if err != nil {
		return nil, err
	}
	if path.Ext(name) != ".png" {
		b = bytes.ReplaceAll(b, []byte("\r\n"), []byte("\n"))
	}
	return b, nil
}
func collect(root string) (map[string]entry, error) {
	files := map[string]entry{}
	list, err := readRegular(root, "deploy/assets.list")
	if err != nil {
		return nil, err
	}
	for _, name := range strings.Fields(string(list)) {
		switch path.Ext(name) {
		case ".html", ".css", ".js", ".png", ".svg", ".webmanifest":
		default:
			return nil, errors.New("ekstensi aset tidak diizinkan")
		}
		target := "frontend/" + name
		if _, duplicate := files[target]; duplicate {
			return nil, errors.New("aset berulang")
		}
		b, err := readRegular(root, target)
		if err != nil {
			return nil, err
		}
		files[target] = entry{b, 0644}
	}
	names := []string{
		"README.md", "CHANGELOG.md", ".env.example",
		"deploy/assets.list", "deploy/schema.json", "deploy/runtime-grants.sql",
		"deploy/server.env.example", "deploy/migrate.env.example", "deploy/smoke.sh",
		"deploy/nginx/ulaundry.conf.example", "deploy/cloudflared/ulaundry.yml.example",
		"deploy/systemd/ulaundry.service", "deploy/systemd/ulaundry-migrate@.service",
		"deploy/systemd/ulaundry-backup.service", "deploy/systemd/ulaundry-backup.timer",
		"deploy/systemd/ulaundry-backup-retention.service", "deploy/systemd/ulaundry-backup-retention.timer",
		"deploy/backup/settings.json.example", "deploy/backup/recovery.json.example", "deploy/backup/restore-test.json.example",
		"scripts/pg-backup.py", "scripts/catalog-demo.sql",
		"docs/acceptance-criteria.md", "docs/api.md", "docs/architecture.md", "docs/audit.md",
		"docs/backup-restore.md", "docs/business-rules.md", "docs/database.md", "docs/deployment.md",
		"docs/finance.md", "docs/privacy.md", "docs/pwa.md", "docs/release-checklist.md", "docs/reports.md",
		"docs/runbook.md", "docs/security.md", "docs/testing.md", "docs/ui.md",
	}
	for _, pattern := range []string{"migrations/*.up.sql", "docs/progress/day-[0-9][0-9].md"} {
		matches, err := fs.Glob(os.DirFS(root), pattern)
		if err != nil {
			return nil, err
		}
		names = append(names, matches...)
	}
	for _, name := range names {
		b, err := readRegular(root, name)
		if err != nil {
			return nil, err
		}
		mode := int64(0644)
		if path.Ext(name) == ".sh" {
			mode = 0755
		}
		files[name] = entry{b, mode}
	}
	return files, nil
}
func checksums(files map[string]entry) []byte {
	var b strings.Builder
	for _, name := range sortedKeys(files) {
		hash := sha256.Sum256(files[name].data)
		fmt.Fprintf(&b, "%x  %s\n", hash, name)
	}
	return []byte(b.String())
}
func writeArchive(out io.Writer, id string, files map[string]entry, epoch time.Time) error {
	gz := gzip.NewWriter(out)
	gz.Header.OS = 255
	tw := tar.NewWriter(gz)
	for _, name := range sortedKeys(files) {
		if !fs.ValidPath(name) {
			return errors.Join(errors.New("path archive tidak valid"), tw.Close(), gz.Close())
		}
		v := files[name]
		if err := tw.WriteHeader(&tar.Header{Name: id + "/" + name, Mode: v.mode, Size: int64(len(v.data)), ModTime: epoch, Typeflag: tar.TypeReg, Format: tar.FormatUSTAR}); err != nil {
			return errors.Join(err, tw.Close(), gz.Close())
		}
		if _, err := tw.Write(v.data); err != nil {
			return errors.Join(err, tw.Close(), gz.Close())
		}
	}
	return errors.Join(tw.Close(), gz.Close())
}
