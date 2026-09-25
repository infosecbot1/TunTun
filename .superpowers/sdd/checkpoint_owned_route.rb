require_relative 'integrate_owned_route'
paths = PROD + TESTS + %w[tests/integration/search/test_search_owned_route_candidate_gap.py tests/integration/search/test_search_owned_route_preservation.py]
diff = ''
manifest = []
paths.each do |path|
  before = '.superpowers/sdd/search-owned-route-integration-before/' + path
  before = '/dev/null' unless File.exist?(before)
  output, status = Open3.capture2e('diff', '-u', '--label', 'before/' + path, '--label', 'after/' + path, before, path)
  raise output unless [0,1].include?(status.exitstatus)
  diff += output
  manifest << "#{Digest::SHA256.file(path).hexdigest}  #{path}"
end
write('.superpowers/sdd/search-owned-route-integration-task-1.diff', diff)
write('.superpowers/sdd/search-owned-route-integration-final.sha256', manifest.join("\n") + "\n")
