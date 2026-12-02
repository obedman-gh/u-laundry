package http

import (
	"net/http"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

func TestReleaseAssetAllowlistMatchesServer(t *testing.T) {
	_, source, _, _ := runtime.Caller(0)
	b, err := os.ReadFile(filepath.Join(filepath.Dir(source), "..", "..", "deploy", "assets.list"))
	if err != nil {
		t.Fatal(err)
	}
	seen := map[string]bool{}
	for _, name := range strings.Fields(string(b)) {
		if !publicAssetNames["/"+name] || seen[name] {
			t.Fatal("unreviewed or duplicate release asset", name)
		}
		seen[name] = true
	}
	if len(seen) != len(publicAssetNames) {
		t.Fatal("release omits public assets")
	}
	if err := ValidatePublicAssets(http.Dir(filepath.Join(filepath.Dir(source), "..", "..", "frontend"))); err != nil {
		t.Fatal(err)
	}
	if err := ValidatePublicAssets(http.Dir(t.TempDir())); err == nil {
		t.Fatal("empty STATIC_DIR accepted")
	}
}
